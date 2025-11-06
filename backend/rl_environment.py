# In back/rl_environment.py
import os
import pandas as pd
import numpy as np
from urllib.parse import quote_plus
from dotenv import load_dotenv
import statsmodels.api as sm
from sklearn.preprocessing import StandardScaler
from flask import Flask
from flask_pymongo import PyMongo

# --- CONFIGURATION ---
# We can easily add more competitors by changing this
N_COMPETITORS = 2
# State features: cost, comp1, comp2, forecast, month, day_of_week
STATE_SIZE = 1 + N_COMPETITORS + 3 

class PricingEnv:
    """
    The Reinforcement Learning Environment for Dynamic Pricing.
    - STATE: [cost, comp1, comp2, forecast, month, day_of_week]
    - ACTION: Currency offset from competitor_1 (e.g., -5, 0, +5)
    - REWARD: Profit
    """
    
    def __init__(self, historical_data, forecast_data, elasticities):
        super(PricingEnv, self).__init__()
        
        self.df = historical_data.copy()
        self.forecast_data = forecast_data.copy()
        self.elasticities = elasticities

        # --- Action Definition ---
        # Actions are currency offsets from the *primary competitor's price*
        self.action_space = [
            -10.0,  # $10 cheaper than competitor 1
            -5.0,   # $5 cheaper
            0.0,    # Match competitor 1
            5.0,    # $5 more expensive
            10.0    # $10 more expensive
        ]
        self.action_size = len(self.action_space)

        # --- State Definition ---
        self.scaler = StandardScaler()
        self._prepare_state_data() 
        self.state_size = self.scaled_state_data.shape[1]

        self.current_step = 0
        self.max_steps = len(self.df)
        print(f"Env initialized. State size: {self.state_size}, Action size: {self.action_size}, Steps: {self.max_steps}")

    def _prepare_state_data(self):
        """Prepares the state dataframe for scaling and quick lookup."""
        if not self.forecast_data.empty:
            self.df = pd.merge(
                self.df, 
                self.forecast_data, 
                on=['date', 'category'], 
                how='left'
            )
            # Use historical demand to fill missing forecasts
            self.df['yhat'] = self.df['yhat'].fillna(self.df['units_sold'])
        else:
            print("Warning: No forecast data found. Using historical demand as forecast.")
            self.df['yhat'] = self.df['units_sold']

        self.df['month'] = self.df['date'].dt.month
        self.df['day_of_week'] = self.df['date'].dt.dayofweek
        
        # --- Define NEW state columns ---
        state_columns = ['cost_per_unit']
        
        # Add competitor columns dynamically
        for i in range(1, N_COMPETITORS + 1):
            col_name = f'competitor_price_{i}'
            if col_name not in self.df.columns:
                print(f"Warning: '{col_name}' not found. Simulating it based on 'your_price'.")
                self.df[col_name] = self.df['your_price'] * np.random.uniform(0.95 + (i*0.01), 1.05 + (i*0.01), size=len(self.df))
            
            state_columns.append(col_name) # Add to state
        
        state_columns.extend(['yhat', 'month', 'day_of_week'])
        
        # Drop any rows where these critical inputs are missing
        self.df.dropna(subset=state_columns, inplace=True)
        self.df.reset_index(drop=True, inplace=True) 
        
        state_data = self.df[state_columns]
        
        # Save feature names for the scaler
        self.feature_names_in_ = state_data.columns.tolist()
        self.scaled_state_data = self.scaler.fit_transform(state_data)
        self.max_steps = len(self.df) # Update max_steps after dropping rows

    def _get_current_state(self):
        """Returns the scaled state for the current step."""
        if self.current_step >= self.max_steps:
             return np.zeros(self.state_size)
        return self.scaled_state_data[self.current_step]

    def reset(self):
        """Resets the environment to the beginning."""
        self.current_step = 0
        return self._get_current_state()

    def step(self, action_index):
        """Performs one step in the environment."""
        
        current_row = self.df.iloc[self.current_step].copy()
        
        action = self.action_space[action_index]
        
        # --- Calculate New Price ---
        competitor_price_1 = current_row['competitor_price_1']
        cost = current_row['cost_per_unit']
        
        # NEW PRICE LOGIC: Competitor Price + Action Offset
        new_price = competitor_price_1 + action
        
        # --- Calculate Reward (Profit) ---
        reward = 0
        if new_price <= cost:
            reward = -100  # Penalize unprofitable prices
            new_price = cost * 1.01 # Set to minimum for calculation
        
        category = current_row['category']
        beta = self.elasticities.get(category, -1.0)
        
        base_demand_forecast = current_row['yhat']
        base_price_historical = current_row['your_price'] 
        
        if base_price_historical == 0: base_price_historical = 1.0 # Avoid division by zero
        
        price_ratio = new_price / base_price_historical
        # Add safety clip to prevent extreme demand explosion/collapse
        price_ratio = np.clip(price_ratio, 0.5, 2.0) 
        
        predicted_demand = base_demand_forecast * (price_ratio ** beta)
        predicted_demand_units = max(0, int(round(predicted_demand)))

        if new_price > cost:
            profit_per_unit = new_price - cost
            reward = profit_per_unit * predicted_demand_units
        
        # --- Get Next State ---
        self.current_step += 1
        next_state = self._get_current_state()
        done = self.current_step >= self.max_steps
        
        return next_state, reward, done, {}

    
def get_env_data():
    """
    Main function to connect to DB, load all data, estimate elasticity,
    and return the fully prepared PricingEnv.
    """
    print("Loading data for RL Environment...")
    
    load_dotenv()
    DB_USER = os.getenv('DB_USER')
    DB_PASS = os.getenv('DB_PASS')
    CLUSTER_URL = os.getenv('CLUSTER_URL')
    DB_NAME = "dynamic_pricing"
    
    if not all([DB_USER, DB_PASS, CLUSTER_URL]):
        raise Exception("Database credentials not found in .env file.")
        
    app = Flask(__name__)
    escaped_user = quote_plus(DB_USER)
    escaped_pass = quote_plus(DB_PASS)
    MONGO_URI = f"mongodb+srv://{escaped_user}:{escaped_pass}@{CLUSTER_URL}/{DB_NAME}?retryWrites=true&w=majority"
    app.config["MONGO_URI"] = MONGO_URI
    
    mongo = PyMongo(app)
    
    sales_db = mongo.db.sales_history
    forecast_db = mongo.db.demand_forecasts

    historical_df = pd.DataFrame(list(sales_db.find({})))
    forecast_df = pd.DataFrame(list(forecast_db.find({})))

    if historical_df.empty:
        raise Exception("No data found in 'sales_history'. Upload data via the app first.")

    historical_df['date'] = pd.to_datetime(historical_df['date'])
    
    # Rename mapped columns to what this script expects
    historical_df.rename(columns={
        'your_price': 'your_price',
        'demand': 'units_sold',
        'cost_per_unit': 'cost_per_unit'
    }, inplace=True)

    if not forecast_df.empty:
        forecast_df['ds'] = pd.to_datetime(forecast_df['ds'])
        forecast_df.rename(columns={'ds': 'date'}, inplace=True)
        forecast_df = forecast_df[['date', 'category', 'yhat']]
    else:
        print("Warning: No forecast data found. Will use historical demand as forecast.")

    print(f"Loaded {len(historical_df)} historical records.")
    
   # In back/rl_environment.py
# ... inside the get_env_data() function ...

    # --- 3. Estimate Price Elasticity (beta) ---
    elasticities = {}
    
    # --- THIS IS THE NEW, PERFECTED LOGIC ---
    # We set a "common sense" default elasticity.
    # A value of -1.5 means a 10% price increase causes a ~15% demand drop.
    DEFAULT_ELASTICITY = -1.5
    # We will only accept a calculated beta if it's "meaningfully negative"
    MIN_ELASTICITY_THRESHOLD = -0.1 
    # ----------------------------------------

    for cat in historical_df['category'].unique():
        cat_df = historical_df[historical_df['category'] == cat].copy()
        
        # Check if we have enough data to even try a regression
        if len(cat_df) < 10 or cat_df['your_price'].nunique() < 3:
            print(f"Skipping elasticity for {cat}: not enough data or price variation.")
            elasticities[cat] = DEFAULT_ELASTICITY
            print(f"Using default elasticity for {cat}: {DEFAULT_ELASTICITY}")
            continue

        # Try the log-log regression
        cat_df['log_demand'] = np.log1p(cat_df['units_sold'])
        cat_df['log_price'] = np.log1p(cat_df['your_price'])
        
        X = sm.add_constant(cat_df['log_price'])
        y = cat_df['log_demand']
        
        try:
            model = sm.OLS(y, X).fit()
            beta = model.params.get('log_price', DEFAULT_ELASTICITY)
            
            # --- Robustness Check ---
            # If beta is positive, NaN, or effectively zero, it's garbage.
            if pd.isna(beta) or beta > MIN_ELASTICITY_THRESHOLD:
                if not pd.isna(beta):
                    print(f"Warning: Calculated elasticity for {cat} was {beta:.4f} (unreliable).")
                print(f"Overriding {cat} elasticity to default: {DEFAULT_ELASTICITY}")
                beta = DEFAULT_ELASTICITY
            else:
                 print(f"Successfully calculated elasticity for {cat}: {beta:.4f}")
                 
        except Exception as e:
            print(f"Elasticity calculation failed for {cat}: {e}")
            beta = DEFAULT_ELASTICITY
            
        elasticities[cat] = beta

    # --- 4. Create and return the environment ---
    env = PricingEnv(historical_df, forecast_df, elasticities)
    print(f"RL Environment created.")
    return env

# ... (the rest of your rl_environment.py file) ...
if __name__ == '__main__':
    print("--- Testing RL Environment Setup ---")
    try:
        env = get_env_data()
        state = env.reset()
        done = False
        total_reward = 0
        steps = 0
        while not done:
            action = np.random.choice(env.action_size) 
            next_state, reward, done, _ = env.step(action)
            total_reward += reward
            steps += 1
            state = next_state
        
        print(f"\n--- Environment Test Complete ---")
        print(f"Ran for {steps} steps (total rows after cleaning).")
        print(f"Total random-action profit: {total_reward:,.2f}")

    except Exception as e:
        print(f"\n--- Environment Test FAILED ---")
        print(f"Error: {e}")