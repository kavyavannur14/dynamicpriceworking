# In back/app.py
import os
import numpy as np
import pandas as pd
import joblib
import torch
import datetime
import subprocess
import sys 
import uuid
import time
from threading import Lock, Thread
from werkzeug.utils import secure_filename
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_pymongo import PyMongo
from dotenv import load_dotenv
from urllib.parse import quote_plus
import traceback

# --- CONFIGURATION ---
N_COMPETITORS = 2 # Must match rl_environment.py

# -----------------------
# Load env and init app
# -----------------------
load_dotenv()
app = Flask(__name__)
# Allow requests from your React app (Port 3000)
CORS(app, resources={r"/api/*": {"origins": "http://localhost:3001"}})
# -----------------------
# MongoDB
# -----------------------
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
CLUSTER_URL = os.getenv("CLUSTER_URL")
DB_NAME = os.getenv("DB_NAME", "dynamic_pricing")

mongo = None
try:
    escaped_user = quote_plus(DB_USER)
    escaped_pass = quote_plus(DB_PASS)
    MONGO_URI = f"mongodb+srv://{escaped_user}:{escaped_pass}@{CLUSTER_URL}/{DB_NAME}?retryWrites=true&w=majority"
    app.config["MONGO_URI"] = MONGO_URI
    mongo = PyMongo(app)
    mongo.cx.admin.command('ping') 
    print("✅ MongoDB connected.")
except Exception as e:
    print(f"⚠️ MongoDB connection failed: {e}. Running without persistence.")
    mongo = None

# -----------------------
# Directories & Paths
# -----------------------
UPLOAD_FOLDER = os.path.join(os.getcwd(), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config.setdefault("UPLOAD_FOLDER", UPLOAD_FOLDER)
# Limit uploads to 16MB by default
app.config.setdefault("MAX_CONTENT_LENGTH", 16 * 1024 * 1024)
ALLOWED_EXTENSIONS = {"csv", "xls", "xlsx"}

# This will be our single source of truth for EDA endpoints
PROCESSED_DATA_PATH = os.path.join(app.config["UPLOAD_FOLDER"], "processed_data.csv") 

# In-memory cache for processed dataframe to avoid losing UI state while background training runs
_PROCESSED_DF_CACHE = None
_PROCESSED_DF_MTIME = 0.0
_PROCESSED_DF_LOCK = Lock()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# -----------------------
# Load ML Models
# -----------------------
SCALER_PATH = "scaler.gz"
ACTION_SPACE_PATH = "action_space.pkl"
MODEL_PATH = "dqn_model.pth"
FEATURES_PATH = "scaler_features.pkl"

scaler = None
price_actions = None
agent = None
scaler_features = None

def load_models():
    """Loads all ML models, scaler, and action space."""
    global scaler, price_actions, agent, scaler_features, N_COMPETITITORS
    try:
        if os.path.exists(SCALER_PATH):
            scaler = joblib.load(SCALER_PATH)
            print(f"✅ Loaded scaler from {SCALER_PATH}")
        else:
            print("⚠️ Scaler not found. Waiting for training...")
            scaler = None

        if os.path.exists(ACTION_SPACE_PATH):
            price_actions = joblib.load(ACTION_SPACE_PATH)
            print(f"✅ Loaded action space from {ACTION_SPACE_PATH}: {price_actions}")
        else:
            print("⚠️ Action space not found. Using default. Waiting for training...")
            price_actions = [-10.0, -5.0, 0.0, 5.0, 10.0] # Default
            
        if os.path.exists(FEATURES_PATH):
            scaler_features = joblib.load(FEATURES_PATH)
            print(f"✅ Loaded scaler features: {scaler_features}")
        else:
            print("⚠️ Scaler features not found. State array order may be unreliable.")
            # This default MUST match the order in rl_environment.py
            scaler_features = ['cost_per_unit', 'competitor_price_1', 'competitor_price_2', 'yhat', 'month', 'day_of_week']

        
        state_size = len(scaler_features)
        action_size = len(price_actions)

        if os.path.exists(MODEL_PATH):
            from dqn_agent import DQNAgent # Import here
            agent = DQNAgent(state_size=state_size, action_size=action_size)
            agent.qnetwork_local.load_state_dict(torch.load(MODEL_PATH))
            agent.qnetwork_local.eval()
            print(f"✅ Loaded DQN agent from {MODEL_PATH}")
        else:
            print("⚠️ DQN model file not found. Waiting for training...")
            agent = None

    except Exception as e:
        print(f"⚠️ Error loading ML models: {e}")
        scaler, price_actions, agent, scaler_features = None, None, None, None

load_models() # Load on startup

# -----------------------
# Helper: Column Mapper
# -----------------------
FLEXIBLE_MAP = {
    "date": ["date", "purchase_timestamp", "timestamp", "transaction_date"],
    "category": ["category", "product_category", "productcategory"],
    "your_price": ["your_price", "price", "selling_price", "amount"],
    "demand": ["units_sold", "demand", "quantity", "units", "qty"],
    "cost_per_unit": ["cost_per_unit", "cost", "cost_price", "cogs"]
}
# Add dynamic competitor keys
for i in range(1, N_COMPETITORS + 1):
    FLEXIBLE_MAP[f"competitor_price_{i}"] = [
        f"competitor_price_{i}", f"competitor_{i}", f"comp_{i}_price", 
        f"competitor{i}_price", f"competitorprice{i}"
    ]

def map_columns_case_insensitive(df):
    orig_cols = df.columns.tolist()
    # Normalize column names: lower, strip, replace space with _
    normalized_map = {c: c.strip().lower().replace(' ', '_') for c in orig_cols}
    df = df.rename(columns=normalized_map)
    mapped = pd.DataFrame()
    
    # Get normalized variant names
    normalized_variants = {target: [v.strip().lower().replace(' ', '_') for v in variants] 
                           for target, variants in FLEXIBLE_MAP.items()}

    for target, variants in normalized_variants.items():
        match = next((c for c in df.columns if c in variants), None)
        if match is not None:
            mapped[target] = df[match]
        else:
            # Fill defaults
            if target == "demand":
                mapped[target] = 1
            elif target == "cost_per_unit":
                if "your_price" in mapped:
                    mapped[target] = mapped["your_price"] * 0.6 # 60% default cost
                else:
                    mapped[target] = 0.0
            elif "competitor_price" in target:
                if "your_price" in mapped:
                    print(f"Warning: '{target}' not found. Defaulting to 'your_price'.")
                    mapped[target] = mapped["your_price"]
                else:
                    mapped[target] = 0.0
            else:
                mapped[target] = None 
    return mapped, orig_cols


def _ensure_minimum_columns(mapped_df, raw_df):
    """Ensure mapped_df contains the ML-required minimum columns.
    If some are missing, try to infer from raw_df or fill sensible defaults.
    Required: ['date','category','your_price','demand','cost_per_unit']
    """
    df = mapped_df.copy()
    required = ['date', 'category', 'your_price', 'demand', 'cost_per_unit']

    # If price missing or all-null, try to take first numeric column from raw_df
    if 'your_price' not in df.columns or (df['your_price'].isnull().all() if 'your_price' in df.columns else True):
        numeric = raw_df.select_dtypes(include=['number']).columns.tolist()
        if numeric:
            df['your_price'] = raw_df[numeric[0]]
        else:
            # try coercion
            for c in raw_df.columns:
                coerced = pd.to_numeric(raw_df[c], errors='coerce')
                if coerced.notna().sum() > 0:
                    df['your_price'] = coerced
                    break

    # Date: try to coerce any column that parses well
    if 'date' not in df.columns or (df['date'].isnull().all() if 'date' in df.columns else True):
        for c in raw_df.columns:
            parsed = pd.to_datetime(raw_df[c], errors='coerce')
            if parsed.notna().sum() > (len(raw_df) * 0.1):
                df['date'] = parsed
                break

    # demand: fallback to quantity-like or 1
    if 'demand' not in df.columns or (df['demand'].isnull().all() if 'demand' in df.columns else True):
        qty_col = next((c for c in raw_df.columns if str(c).lower() in ('qty', 'quantity', 'units', 'units_sold')), None)
        if qty_col:
            df['demand'] = pd.to_numeric(raw_df[qty_col], errors='coerce').fillna(1).astype(int)
        else:
            df['demand'] = 1

    # category: fallback to first non-numeric column or 'Unknown'
    if 'category' not in df.columns or (df['category'].isnull().all() if 'category' in df.columns else True):
        for c in raw_df.columns:
            if raw_df[c].dtype == object:
                df['category'] = raw_df[c].astype(str)
                break
        if 'category' not in df.columns:
            df['category'] = 'Unknown'

    # cost_per_unit: default to 60% of your_price if missing
    if 'cost_per_unit' not in df.columns or (df['cost_per_unit'].isnull().all() if 'cost_per_unit' in df.columns else True):
        if 'your_price' in df.columns:
            df['cost_per_unit'] = (pd.to_numeric(df['your_price'], errors='coerce') * 0.6).round(6)
        else:
            df['cost_per_unit'] = 0.0

    # Ensure all required columns exist
    for c in required:
        if c not in df.columns:
            if c == 'demand':
                df[c] = 1
            elif c == 'cost_per_unit' and 'your_price' in df.columns:
                df[c] = (pd.to_numeric(df['your_price'], errors='coerce') * 0.6).round(6)
            else:
                df[c] = pd.NA

    return df[required]

# -----------------------
# Endpoint: Data Status
# -----------------------
@app.route("/api/data-status", methods=["GET"])
def get_data_status():
    """Check if processed data exists and is valid."""
    try:
        df = get_processed_df()
        if df is None or len(df) == 0:
            return jsonify({"hasData": False})
        return jsonify({"hasData": True})
    except Exception as e:
        return jsonify({"hasData": False, "error": str(e)})

# -----------------------
# Endpoint: Upload dataset
# -----------------------
@app.route("/api/upload", methods=["POST"])
def api_upload():
    global PROCESSED_DATA_PATH, _PROCESSED_DF_CACHE, _PROCESSED_DF_MTIME
    try:
        file_key = "file" if "file" in request.files else "dataset"
        if file_key not in request.files:
            return jsonify({"error": "No file uploaded. Use form key 'file' or 'dataset'."}), 400

        uploaded = request.files[file_key]
        if uploaded.filename == "":
            return jsonify({"error": "Empty filename."}), 400

        if not allowed_file(uploaded.filename):
            return jsonify({"error": f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"}), 400

        # Sanitize filename and add a unique prefix to avoid overwrites
        safe_name = secure_filename(uploaded.filename)
        unique_name = f"{int(time.time())}_{uuid.uuid4().hex}_{safe_name}"
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
        uploaded.save(save_path)
        print(f"📥 Saved uploaded file to {save_path}")

        # Robust read: try excel, then csv, then csv with no header fallback
        raw_df = None
        try:
            if save_path.lower().endswith((".xls", ".xlsx")):
                raw_df = pd.read_excel(save_path)
            else:
                raw_df = pd.read_csv(save_path)
        except Exception as e:
            print(f"Warning reading with header: {e}; trying header=None fallback")
            try:
                raw_df = pd.read_csv(save_path, header=None)
                raw_df.columns = [f"col_{i}" for i in range(len(raw_df.columns))]
            except Exception as e2:
                print(f"Failed to read uploaded file: {e2}")
                return jsonify({"error": "Failed to parse uploaded file."}), 400

        # Map columns case-insensitively
        mapped_df, _ = map_columns_case_insensitive(raw_df)

        # Ensure ML's minimum required columns exist (inference/fallbacks)
        try:
            need_infer = False
            for c in ['date', 'category', 'your_price', 'demand', 'cost_per_unit']:
                if c not in mapped_df.columns or mapped_df[c].isnull().all():
                    need_infer = True
                    break
            if need_infer:
                mapped_df = _ensure_minimum_columns(mapped_df, raw_df)
        except Exception:
            mapped_df = _ensure_minimum_columns(mapped_df, raw_df)

        # Normalize types and drop clearly invalid rows
        mapped_df['date'] = pd.to_datetime(mapped_df['date'], errors='coerce')
        mapped_df['your_price'] = pd.to_numeric(mapped_df['your_price'], errors='coerce')
        mapped_df['demand'] = pd.to_numeric(mapped_df['demand'], errors='coerce').fillna(1).astype(int)
        mapped_df['cost_per_unit'] = pd.to_numeric(mapped_df['cost_per_unit'], errors='coerce')

        # Drop rows that are missing price (critical) or category
        mapped_df = mapped_df.dropna(subset=['your_price']).reset_index(drop=True)

        # Save processed CSV locally (our "source of truth")
        mapped_df.to_csv(PROCESSED_DATA_PATH, index=False)
        print(f"✅ Processed CSV saved to {PROCESSED_DATA_PATH}")

        # Update in-memory cache (thread-safe)
        with _PROCESSED_DF_LOCK:
            _PROCESSED_DF_CACHE = mapped_df.copy()
            try:
                _PROCESSED_DF_MTIME = os.path.getmtime(PROCESSED_DATA_PATH)
            except Exception:
                _PROCESSED_DF_MTIME = time.time()

        # Save to MongoDB (best-effort)
        if mongo:
            try:
                sales = mongo.db.sales_history
                sales.delete_many({})
                mapped_df_mongo = mapped_df.copy()
                mapped_df_mongo['date'] = mapped_df_mongo['date'].apply(lambda x: pd.to_datetime(x))
                sales.insert_many(mapped_df_mongo.to_dict("records"))
                print(f"✅ Inserted {len(mapped_df)} records into MongoDB.sales_history")
            except Exception as e:
                print(f"⚠️ MongoDB insert failed: {e}")

        # Run forecasting + training in a background thread so the API returns quickly and the frontend
        # doesn't hang or lose state while long-running jobs execute.
        def _background_workflow(saved_file_path):
            python_exe = sys.executable
            try:
                print("🚀 Background: Starting forecaster.py...")
                p1 = subprocess.Popen([python_exe, "forecaster.py"])
                p1.wait()
                print("✅ Background: forecaster.py finished.")

                print("🚀 Background: Starting train.py...")
                p2 = subprocess.Popen([python_exe, "train.py"])
                p2.wait()
                print("✅ Background: train.py finished.")

                # Reload models after training
                try:
                    load_models()
                except Exception as e:
                    print(f"⚠️ Background: Failed to reload models: {e}")
            except Exception as e:
                print(f"⚠️ Background job failed: {e}")

        bg_thread = Thread(target=_background_workflow, args=(save_path,), daemon=True)
        bg_thread.start()

        return jsonify({"message": f"File processed ({len(mapped_df)} rows). Background forecasting/training started.", "processed_path": PROCESSED_DATA_PATH}), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500

# -----------------------
# Helper: get forecast
# -----------------------
def get_demand_forecast_from_mongo(category_name):
    """Return forecasted demand for today for the given category. default 1.0"""
    try:
        if not mongo: return 1.0
        today_str = datetime.datetime.now().strftime("%Y-%m-%d")
        fc = mongo.db.demand_forecasts.find_one({"category": category_name, "ds": today_str})
        if fc and "yhat" in fc:
            return float(fc["yhat"])
        # Fallback: get most recent forecast for this category
        fc2 = mongo.db.demand_forecasts.find_one(
            {"category": category_name},
            sort=[("ds", -1)]
        )
        if fc2 and "yhat" in fc2:
            print(f"Note: No forecast for today ({today_str}). Using last available forecast from {fc2['ds']}.")
            return float(fc2["yhat"])
        
        print(f"⚠️ No forecast found for {category_name}; returning 1.0")
        return 1.0
    except Exception as e:
        print(f"⚠️ Error fetching forecast: {e}")
        return 1.0

# -----------------------
# Endpoint: Recommendation
# -----------------------
@app.route("/api/recommend_price", methods=["POST"])
def api_recommend_price():
    """
    Expects JSON:
    {
      "cost": 80,
      "competitor_prices": [100, 105],  <-- NOW A LIST
      "category": "Electronics"
    }
    """
    try:
        payload = request.get_json(force=True)
        if payload is None: return jsonify({"error": "Invalid JSON body"}), 400

        cost = float(payload.get("cost"))
        competitor_prices = payload.get("competitor_prices", [])
        category = payload.get("category")
        
        if not all([cost is not None, competitor_prices, category]):
             return jsonify({"error": "Missing field. Required: cost, competitor_prices (list), category"}), 400

        if agent is None or scaler is None or price_actions is None:
            load_models() # Try to reload
            if agent is None:
                return jsonify({"error": "DQN model not loaded. Train model first."}), 500
            if scaler is None:
                return jsonify({"error": "Scaler not loaded. Train model first."}), 500

        # --- Build State ---
        demand_forecast = get_demand_forecast_from_mongo(category)
        today = datetime.datetime.now()
        month = today.month
        day_of_week = today.weekday()

        # Build state array dynamically to match N_COMPETITORS
        state_unscaled_list = [cost]
        for i in range(N_COMPETITORS):
            if i < len(competitor_prices):
                state_unscaled_list.append(float(competitor_prices[i]))
            else:
                # If merchant only gives 1 price, use it for all competitor slots
                state_unscaled_list.append(float(competitor_prices[0])) 
        
        state_unscaled_list.extend([demand_forecast, month, day_of_week])
        
        if len(state_unscaled_list) != scaler.n_features_in_:
             return jsonify({"error": f"State size mismatch. Model expects {scaler.n_features_in_} features, but got {len(state_unscaled_list)}."}), 500

        state_unscaled = np.array(state_unscaled_list, dtype=np.float32)

        state_scaled = scaler.transform([state_unscaled])[0]
        action_idx = agent.act(state_scaled, eps=0.0)
        action_value = float(price_actions[action_idx])

        # Apply action logic: relative to *first* competitor
        competitor_1_price = float(competitor_prices[0])
        recommended_price = round(competitor_1_price + action_value, 2)
        
        profit_margin_analysis = f"Agent chose to be ${action_value:,.2f} relative to Competitor 1 (${competitor_1_price:,.2f})."

        if recommended_price <= cost:
            recommended_price = round(cost * 1.05, 2) # Default 5% margin
            profit_margin_analysis = f"Agent's choice (${action_value:,.2f}) was below cost. Overridden to 5% margin."

        profit_margin = round(((recommended_price - cost) / recommended_price) if recommended_price != 0 else 0.0, 4)

        response = {
            "recommended_price": recommended_price,
            "expected_profit_margin": profit_margin,
            "analysis": {
                "inputs_state": dict(zip(scaler_features, state_unscaled)),
                "agent_decision": {
                    "action_chosen": action_value,
                    "note": profit_margin_analysis
                }
            }
        }
        return jsonify(response), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"Recommendation failed: {str(e)}"}), 500

# -----------------------
# NEW: EDA Endpoints
# -----------------------

def get_processed_df():
    """Helper to load the processed data file with caching to avoid frequent reloads.
    Returns a copy of the cached dataframe if available and up-to-date.
    """
    global _PROCESSED_DF_CACHE, _PROCESSED_DF_MTIME
    if not os.path.exists(PROCESSED_DATA_PATH):
        return None
    try:
        mtime = os.path.getmtime(PROCESSED_DATA_PATH)
        with _PROCESSED_DF_LOCK:
            if _PROCESSED_DF_CACHE is None or mtime != _PROCESSED_DF_MTIME:
                df = pd.read_csv(PROCESSED_DATA_PATH)
                df["date"] = pd.to_datetime(df["date"], errors="coerce")
                # Calculate profit/revenue
                df["profit"] = (df["your_price"] - df["cost_per_unit"]) * df["demand"]
                df["revenue"] = df["your_price"] * df["demand"]
                _PROCESSED_DF_CACHE = df
                _PROCESSED_DF_MTIME = mtime
            return _PROCESSED_DF_CACHE.copy()
    except Exception as e:
        print(f"Error reading processed df (cached): {e}")
        return None

@app.route("/api/eda/overview", methods=["GET"])
def get_eda_overview():
    """Returns high-level cards for the dashboard."""
    df = get_processed_df()
    if df is None:
        return jsonify({"error": "No processed data found. Please upload a file."}), 404
        
    total_revenue = df['revenue'].sum()
    total_profit = df['profit'].sum()
    avg_margin = (total_profit / total_revenue) if total_revenue > 0 else 0
    
    summary = {
        "total_revenue": round(total_revenue, 2),
        "total_profit": round(total_profit, 2),
        "avg_profit_margin": round(avg_margin * 100, 2),
        "total_records": len(df),
        "unique_categories": df['category'].nunique(),
    }
    return jsonify(summary)

@app.route("/api/eda/trends", methods=["GET"])
def get_eda_trends():
    """Returns data for category and weekly trend charts."""
    df = get_processed_df()
    if df is None:
        return jsonify({"error": "No processed data found."}), 404

    # 1. Category performance
    cat_summary = df.groupby('category').agg(
        revenue=('revenue', 'sum'),
        profit=('profit', 'sum')
    ).reset_index()
    cat_summary['revenue'] = cat_summary['revenue'].round(0)
    cat_summary['profit'] = cat_summary['profit'].round(0)

    # 2. Weekly revenue trend
    weekly_summary = df.set_index('date').resample('W').agg(
        revenue=('revenue', 'sum'),
        profit=('profit', 'sum')
    ).reset_index()
    weekly_summary['date_str'] = weekly_summary['date'].dt.strftime('%Y-%m-%d')
    weekly_summary['revenue'] = weekly_summary['revenue'].round(0)
    weekly_summary['profit'] = weekly_summary['profit'].round(0)
    
    response = {
        "category_performance": cat_summary.to_dict('records'),
        "weekly_trend": weekly_summary[['date_str', 'revenue', 'profit']].to_dict('records')
    }
    return jsonify(response)
    
@app.route("/api/training_report", methods=["GET"])
def get_training_report():
    try:
        report_path = "training_log.txt" # training_log.txt
        if not os.path.exists(report_path):
             return jsonify({"report": ["No training report found. Run training first."]}), 404

        with open(report_path, "r") as f:
            lines = f.readlines()
        summary = [line.strip() for line in lines]
        return jsonify({"report": summary})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -----------------------
# Run the app
# -----------------------
if __name__ == "__main__":
    # Use debug=False when subprocessing to avoid double-run issues
    print("Starting Dynamic Pricing Flask app on port 5000...")
    app.run(host="0.0.0.0", port=5000, debug=False)