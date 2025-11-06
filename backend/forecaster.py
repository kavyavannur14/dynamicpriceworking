import os
import pandas as pd
from urllib.parse import quote_plus
from dotenv import load_dotenv
from prophet import Prophet
import time
from flask import Flask
from flask_pymongo import PyMongo

def run_forecasting():
    """
    Connects to MongoDB, reads all product data, trains a Prophet model
    for each category, and saves the 30-day forecast back to MongoDB.
    """
    print("Starting demand forecasting...")
    
    # --- 1. Connect to MongoDB ---
    # Load .env variables
    load_dotenv()
    DB_USER = os.getenv('DB_USER')
    DB_PASS = os.getenv('DB_PASS')
    CLUSTER_URL = os.getenv('CLUSTER_URL')
    DB_NAME = "dynamic_pricing"

    if not all([DB_USER, DB_PASS, CLUSTER_URL]):
        print("ERROR: Database credentials not found in .env file.")
        return

    # Build secure connection string
    escaped_user = quote_plus(DB_USER)
    escaped_pass = quote_plus(DB_PASS)
    MONGO_URI = f"mongodb+srv://{escaped_user}:{escaped_pass}@{CLUSTER_URL}/{DB_NAME}?appName=Cluster0"

    # We create a temporary Flask app context just to connect PyMongo
    app = Flask(__name__)
    app.config["MONGO_URI"] = MONGO_URI
    
    try:
        mongo = PyMongo(app)
        mongo.cx.admin.command('ping') # Test connection
        print("MongoDB connection successful.")
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")
        return

    # Get our two collections
    product_data_db = mongo.db.product_data
    forecast_db = mongo.db.demand_forecasts # This is our new collection

    # --- 2. Get Data from Database ---
    try:
        # Find all documents in the collection
        cursor = product_data_db.find({})
        df = pd.DataFrame(list(cursor))
        
        if df.empty:
            print("No data found in 'product_data' collection. Upload data first.")
            return
            
        print(f"Loaded {len(df)} rows from the database.")

    except Exception as e:
        print(f"Error reading from database: {e}")
        return

    # --- 3. Run Prophet for each Category ---
    all_forecasts = []
    categories = df['category'].unique()
    print(f"Found categories: {categories}")

    for cat in categories:
        print(f"--- Forecasting for category: {cat} ---")
        
        # Prepare data for Prophet: aggregate sales by day for this category
        # Prophet requires columns 'ds' (date) and 'y' (value to predict)
        cat_df = df[df['category'] == cat].copy()
        prophet_df = cat_df.groupby('date').agg(y=('units_sold', 'sum')).reset_index()
        prophet_df.rename(columns={'date': 'ds'}, inplace=True)
        
        if len(prophet_df) < 2:
            print(f"Skipping {cat}: not enough data points (need at least 2).")
            continue

        # Train the model
        model = Prophet()
        model.fit(prophet_df)
        
        # Create a dataframe for future predictions (30 days)
        future = model.make_future_dataframe(periods=30)
        
        # Get the forecast
        forecast = model.predict(future)
        
        # Clean up the forecast to save only what we need
        forecast_to_save = forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].copy()
        forecast_to_save['category'] = cat
        forecast_to_save['ds'] = forecast_to_save['ds'].dt.date.astype(str) # Convert date to string for MongoDB
        
        all_forecasts.append(forecast_to_save)
        print(f"Successfully forecasted {cat}.")

    if not all_forecasts:
        print("No forecasts were generated.")
        return

    # --- 4. Save Forecasts to MongoDB ---
    try:
        # Combine all category forecasts into one big dataframe
        final_forecast_df = pd.concat(all_forecasts)
        forecast_data_list = final_forecast_df.to_dict('records')
        
        # Clear the old forecast collection and insert the new ones
        forecast_db.delete_many({})
        forecast_db.insert_many(forecast_data_list)
        
        print(f"\nSuccess! Saved {len(forecast_data_list)} new forecast records to 'demand_forecasts' collection.")

    except Exception as e:
        print(f"Error saving forecasts to MongoDB: {e}")

# --- 5. Run the Script ---
if __name__ == '__main__':
    start_time = time.time()
    run_forecasting()
    end_time = time.time()
    print(f"Forecasting complete. Total time: {end_time - start_time:.2f} seconds.")