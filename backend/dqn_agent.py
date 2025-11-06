import torch
import torch.nn as nn
import torch.optim as optim
import torch.nn.functional as F
import numpy as np
import random
from collections import deque

class QNetwork(nn.Module):
    """The Neural Network that acts as the agent's 'brain'."""
    def __init__(self, state_size, action_size):
        super(QNetwork, self).__init__()
        # Simple network: 5 inputs -> 64 nodes -> 64 nodes -> 5 outputs (one for each action)
        self.fc1 = nn.Linear(state_size, 64)
        self.fc2 = nn.Linear(64, 64)
        self.fc3 = nn.Linear(64, action_size)

    def forward(self, state):
        x = F.relu(self.fc1(state))
        x = F.relu(self.fc2(x))
        return self.fc3(x) # Returns Q-values for each action

class DQNAgent:
    """The agent that learns to interact with the environment."""
    def __init__(self, state_size, action_size):
        self.state_size = state_size
        self.action_size = action_size
        
        # --- Q-Network setup ---
        # Main model (gets trained)
        self.qnetwork_local = QNetwork(state_size, action_size)
        # Target model (used to stabilize learning)
        self.qnetwork_target = QNetwork(state_size, action_size)
        # Optimizer (Adam is a good default)
        self.optimizer = optim.Adam(self.qnetwork_local.parameters(), lr=5e-4)

        # --- Replay Memory ---
        # Stores past experiences for the agent to learn from
        self.memory = deque(maxlen=10000) # Store 10,000 experiences
        
        self.batch_size = 64      # How many experiences to learn from at once
        self.gamma = 0.99         # Discount factor (how much to value future rewards)
        self.tau = 1e-3           # For soft update of target network
        self.update_every = 4     # How often to train the network
        self.t_step = 0           # Counter for training updates

    def step(self, state, action, reward, next_state, done):
        """Save experience in replay memory, and learn if it's time."""
        # 1. Save experience
        self.memory.append((state, action, reward, next_state, done))
        
        # 2. Learn, if enough samples are available in memory
        self.t_step = (self.t_step + 1) % self.update_every
        if self.t_step == 0:
            if len(self.memory) > self.batch_size:
                experiences = self.sample_memory()
                self.learn(experiences)

    def act(self, state, eps=0.):
        """Returns an action for a given state (epsilon-greedy)."""
        state = torch.from_numpy(state).float().unsqueeze(0)
        
        # Get Q-values from the network
        self.qnetwork_local.eval() # Set model to evaluation mode
        with torch.no_grad():
            action_values = self.qnetwork_local(state)
        self.qnetwork_local.train() # Set model back to training mode

        # --- Epsilon-Greedy Action Selection ---
        # With probability epsilon, take a random action (exploration)
        if random.random() > eps:
            # Take the best action (exploitation)
            return np.argmax(action_values.cpu().data.numpy())
        else:
            # Take a random action
            return random.choice(np.arange(self.action_size))

    def learn(self, experiences):
        """Update Q-network using sampled experiences."""
        states, actions, rewards, next_states, dones = experiences

        # --- Get expected Q values from local model ---
        Q_expected = self.qnetwork_local(states).gather(1, actions)

        # --- Get target Q values from target model ---
        Q_targets_next = self.qnetwork_target(next_states).detach().max(1)[0].unsqueeze(1)
        # Compute Q targets for current states 
        Q_targets = rewards + (self.gamma * Q_targets_next * (1 - dones))

        # --- Compute loss (Mean Squared Error) ---
        loss = F.mse_loss(Q_expected, Q_targets)
        
        # --- Minimize the loss ---
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

        # --- Soft update target network ---
        self.soft_update(self.qnetwork_local, self.qnetwork_target)                     

    def soft_update(self, local_model, target_model):
        """Soft update model parameters: θ_target = τ*θ_local + (1 - τ)*θ_target"""
        for target_param, local_param in zip(target_model.parameters(), local_model.parameters()):
            target_param.data.copy_(self.tau*local_param.data + (1.0-self.tau)*target_param.data)

    def sample_memory(self):
        """Randomly sample a batch of experiences from memory."""
        experiences = random.sample(self.memory, k=self.batch_size)
        
        states = torch.from_numpy(np.vstack([e[0] for e in experiences if e is not None])).float()
        actions = torch.from_numpy(np.vstack([e[1] for e in experiences if e is not None])).long()
        rewards = torch.from_numpy(np.vstack([e[2] for e in experiences if e is not None])).float()
        next_states = torch.from_numpy(np.vstack([e[3] for e in experiences if e is not None])).float()
        dones = torch.from_numpy(np.vstack([e[4] for e in experiences if e is not None]).astype(np.uint8)).float()
  
        return (states, actions, rewards, next_states, dones)

    def save(self, filename="dqn_model.pth"):
        """Saves the trained model's weights."""
        torch.save(self.qnetwork_local.state_dict(), filename)
        print(f"\nModel saved to {filename}")