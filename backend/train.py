# In back/train.py
import torch
import numpy as np
from collections import deque
from rl_environment import get_env_data  # Import from our other file
from dqn_agent import DQNAgent          # Import from our new file
import joblib
import sys
import os

# --- Setup Logging ---
LOG_FILE = "training_log.txt"
if os.path.exists(LOG_FILE):
    os.remove(LOG_FILE) # Clear old log

def log_message(message):
    """Prints to console and appends to log file."""
    print(message)
    with open(LOG_FILE, "a") as f:
        f.write(message + "\n")

def train_dqn():
    """Main training loop with business-friendly logging."""
    log_message("🚀 Starting Price Optimization Training")
    log_message("This may take a few minutes. The AI will learn from your historical data.")
    
    try:
        env = get_env_data()
        state_size = env.state_size
        action_size = env.action_size
        agent = DQNAgent(state_size=state_size, action_size=action_size)
        log_message("✅ Initial setup complete - analyzing your data...")

        # --- 2. Save the scaler and action space ---
        joblib.dump(env.scaler, 'scaler.gz')
        log_message("Scaler saved to scaler.gz")
        
        # Save feature names for debugging the API
        feature_names = env.feature_names_in_
        joblib.dump(feature_names, 'scaler_features.pkl')
        log_message(f"State features: {list(feature_names)}")
        
        joblib.dump(env.action_space, 'action_space.pkl')
        log_message(f"Action space saved: {env.action_space}")
        
    except Exception as e:
        log_message(f"FATAL: Failed to initialize environment: {e}")
        return

    # --- 3. Set Training Parameters (reduced for smaller dataset) ---
    n_episodes = 100         # Reduced episodes since dataset has only ~2000 records
    eps_start = 1.0          # Starting exploration rate (100% random)
    eps_end = 0.01           # Minimum exploration rate (1% random)
    eps_decay = 0.97         # Faster decay for fewer episodes
    
    scores = []              # List to hold scores (total profit) from each episode
    scores_window = deque(maxlen=100) # Stores last 100 scores
    eps = eps_start          
    
    log_message(f"Starting training for {n_episodes} episodes...")
    for i_episode in range(1, n_episodes + 1):
        state = env.reset()
        score = 0
        done = False
        
        actions_taken = []  # Track actions for logging
        profits = []      # Track profits for analysis
        margins = []      # Track margins
        
        while not done:
            action = agent.act(state, eps)
            next_state, reward, done, info = env.step(action)
            agent.step(state, action, reward, next_state, done)
            
        # Track metrics for business-relevant logging
        if info:
            if 'profit' in info:
                profits.append(info['profit'])
            if 'margin' in info:
                margins.append(info['margin'])
        
        state = next_state
        score += reward
        
        if done:
            # Only log business-relevant metrics
            avg_profit = np.mean(profits) if profits else 0
            avg_margin = np.mean(margins) if margins else 0
            log_message(f"\nTraining Progress:")
            log_message(f"Model Performance - Profit: ${score:,.2f}")
            log_message(f"Average Product Margin: {avg_margin:.1%}")
            break
            
        scores_window.append(score) 
        scores.append(score)
        eps = max(eps_end, eps_decay * eps)
        
        if i_episode % 100 == 0:
            log_message(f'Episode {i_episode}\tAvg Score (Last 100): {np.mean(scores_window):,.2f}')
    
    log_message(f"\nTraining complete. Final Average Score: {np.mean(scores_window):,.2f}")
    
    agent.save()
    log_message("Model dqn_model.pth saved.")
    log_message("--- Training Finished ---")

if __name__ == "__main__":
    train_dqn()