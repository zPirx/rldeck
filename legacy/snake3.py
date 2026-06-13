import tkinter as tk
import random
import torch
import torch.nn as nn
import torch.optim as optim
import threading
from collections import deque

class Game:
    def __init__(self):
        self.grid_size = 15
        self.reset()

    def reset(self):
        self.snake = [(self.grid_size//2, self.grid_size//2)]
        self.food = self.new_food()
        self.direction = (0, 1)  # right
        return self.get_state()

    def new_food(self):
        while True:
            f = (random.randint(0, self.grid_size-1), random.randint(0, self.grid_size-1))
            if f not in self.snake:
                return f

    def get_state(self):
        head_x, head_y = self.snake[0]
        food_x, food_y = self.food
        dy, dx = self.direction

        # Relative food position (normalized)
        rel_x = (food_x - head_x) / self.grid_size
        rel_y = (food_y - head_y) / self.grid_size

        # Check obstacles in 4 directions (relative to current direction)
        front = (head_x + dx, head_y + dy)
        back = (head_x - dx, head_y - dy)
        left = (head_x - dx, head_y + dy)
        right = (head_x + dx, head_y - dy)

        obs_front = self.is_obstacle(*front)
        obs_back = self.is_obstacle(*back)
        obs_left = self.is_obstacle(*left)
        obs_right = self.is_obstacle(*right)

        return [rel_x, rel_y, obs_front, obs_back, obs_left, obs_right]

    def is_obstacle(self, x, y):
        if x < 0 or x >= self.grid_size or y < 0 or y >= self.grid_size:
            return True
        for seg in self.snake[1:]:
            if seg == (x, y):
                return True
        return False

    def step(self, action):
        # Convert action to direction vector
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        new_dir = directions[action]

        # Prevent reversing direction
        if self.direction != (-new_dir[0], -new_dir[1]):
            self.direction = new_dir

        head_x, head_y = self.snake[0]
        dy, dx = self.direction
        new_head = (head_y + dy, head_x + dx)

        # Check collision with walls or self
        if (new_head[0] < 0 or new_head[0] >= self.grid_size or
            new_head[1] < 0 or new_head[1] >= self.grid_size or
            new_head in self.snake[1:]):
            return None, -10, True

        # Move snake
        self.snake.insert(0, new_head)

        # Check food collision
        if new_head == self.food:
            self.score = len(self.snake) - 1
            reward = 10
            self.food = self.new_food()
        else:
            self.snake.pop()
            reward = 0

        return self.get_state(), reward, False

class DQN(nn.Module):
    def __init__(self, input_size=6, output_size=4):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_size, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, output_size)
        )

    def forward(self, x):
        return self.net(x)

class AIAgent:
    def __init__(self):
        self.model = DQN()
        self.target_model = DQN()
        self.update_target_net()

        self.memory = deque(maxlen=2000)
        self.batch_size = 64
        self.gamma = 0.95
        self.epsilon = 1.0
        self.epsilon_min = 0.01
        self.epsilon_decay = 0.995
        self.optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        self.criterion = nn.MSELoss()

    def update_target_net(self):
        self.target_model.load_state_dict(self.model.state_dict())

    def get_action(self, state):
        if random.random() < self.epsilon:
            return random.randint(0, 3)  # Random action
        else:
            with torch.no_grad():
                state_tensor = torch.tensor(state, dtype=torch.float)
                q_values = self.model(state_tensor)
                return torch.argmax(q_values).item()

    def remember(self, state, action, reward, next_state, done):
        self.memory.append((state, action, reward, next_state, done))

    def train(self):
        if len(self.memory) < self.batch_size:
            return

        batch = random.sample(self.memory, self.batch_size)
        states, actions, rewards, next_states, dones = zip(*batch)

        states = torch.tensor(states, dtype=torch.float)
        actions = torch.tensor(actions).unsqueeze(1)
        rewards = torch.tensor(rewards, dtype=torch.float)
        next_states = torch.tensor(next_states, dtype=torch.float)
        dones = torch.tensor(dones, dtype=torch.float)

        current_q = self.model(states).gather(1, actions).squeeze()
        with torch.no_grad():
            next_q = self.target_model(next_states).max(1)[0]
            target_q = rewards + (self.gamma * next_q * (1 - dones))

        loss = self.criterion(current_q, target_q)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

        if self.epsilon > self.epsilon_min:
            self.epsilon *= self.epsilon_decay

class SnakeGame:
    def __init__(self, root, initial_sleep=150, speed_factor=0.98):
        self.root = root
        self.size = 20
        self.grid_size = 15
        self.canvas = tk.Canvas(root, width=self.size * self.grid_size,
                                height=self.size * self.grid_size, bg="black")
        self.canvas.pack()

        # Game settings
        self.initial_sleep = initial_sleep
        self.speed_factor = speed_factor

        # Core game logic
        self.game = Game()
        self.ai_agent = None
        self.ai_mode = False
        self.game_over_flag = False
        self.button_frame = None

        # Start game loop
        self.update()

    def update(self):
        if self.game_over_flag:
            return

        # Calculate current speed based on score
        sleep_time = max(30, int(self.initial_sleep * (self.speed_factor ** (len(self.game.snake) // 5))))

        # Handle input
        if not self.ai_mode:
            pass  # Keyboard handled in key bindings below
        else:
            state = self.game.get_state()
            action = self.ai_agent.get_action(state)
            self.game.step(action)  # AI takes action

        # Step game forward
        _, reward, done = self.game.step(self.game.direction)

        if done:
            self.game_over_flag = True
            self.game_over()
            return

        # Draw everything
        self.canvas.delete("all")

        # Draw snake
        for i, (y, x) in enumerate(self.game.snake):
            color = "green" if i == 0 else "darkgreen"
            self.canvas.create_rectangle(
                x*self.size, y*self.size,
                (x+1)*self.size, (y+1)*self.size,
                fill=color
            )

        # Draw food
        fy, fx = self.game.food
        self.canvas.create_oval(
            fx*self.size, fy*self.size,
            (fx+1)*self.size, (fy+1)*self.size,
            fill="red"
        )

        # Display score
        self.root.title(f"Snake Game - Score: {len(self.game.snake)-1}")

        # Schedule next update
        self.root.after(sleep_time, self.update)

    def on_key(self, event):
        if not self.ai_mode:
            if event.keysym == "Up" and self.game.direction != (1, 0):
                self.game.direction = (-1, 0)
            elif event.keysym == "Down" and self.game.direction != (-1, 0):
                self.game.direction = (1, 0)
            elif event.keysym == "Left" and self.game.direction != (0, 1):
                self.game.direction = (0, -1)
            elif event.keysym == "Right" and self.game.direction != (0, -1):
                self.game.direction = (0, 1)

    def game_over(self):
        # Clear canvas
        self.canvas.delete("all")

        # Show final score
        score = len(self.game.snake) - 1
        self.canvas.create_text(
            self.size * self.grid_size // 2,
            self.size * self.grid_size // 3,
            text=f"GAME OVER!\nScore: {score}",
            fill="white",
            font=("Arial", 18)
        )

        # Create single frame for buttons
        if hasattr(self, 'button_frame') and self.button_frame:
            self.button_frame.destroy()

        self.button_frame = tk.Frame(self.root)
        self.button_frame.pack(pady=20)

        # Add buttons to the same frame
        tk.Button(
            self.button_frame,
            text="Restart Game",
            command=self.reset_game,
            font=("Arial", 12),
            bg="#4CAF50",
            fg="white"
        ).pack(side=tk.LEFT, padx=10)

        tk.Button(
            self.button_frame,
            text="Quit",
            command=self.root.destroy,
            font=("Arial", 12),
            bg="#f44336",
            fg="white"
        ).pack(side=tk.RIGHT, padx=10)

    def reset_game(self):
        # Clear button frame
        if hasattr(self, 'button_frame') and self.button_frame:
            self.button_frame.destroy()
            self.button_frame = None

        # Reset game state
        self.game.reset()
        self.ai_mode = False
        self.game_over_flag = False
        self.canvas.delete("all")
        self.update()

def create_start_menu():
    root = tk.Tk()
    root.title("Snake Game - Start Menu")

    title_label = tk.Label(root, text="SNAKE GAME", font=("Arial", 24, "bold"), pady=20)
    title_label.pack()

    # Difficulty selection
    difficulty_frame = tk.Frame(root)
    difficulty_frame.pack(pady=15)

    tk.Label(difficulty_frame, text="Difficulty:", font=("Arial", 12)).pack(side=tk.LEFT)

    difficulty_var = tk.StringVar(value="Medium")

    easy_rb = tk.Radiobutton(
        difficulty_frame,
        text="Easy",
        variable=difficulty_var,
        value="Easy",
        font=("Arial", 10)
    )
    easy_rb.pack(side=tk.LEFT, padx=5)

    medium_rb = tk.Radiobutton(
        difficulty_frame,
        text="Medium",
        variable=difficulty_var,
        value="Medium",
        font=("Arial", 10)
    )
    medium_rb.pack(side=tk.LEFT, padx=5)

    hard_rb = tk.Radiobutton(
        difficulty_frame,
        text="Hard",
        variable=difficulty_var,
        value="Hard",
        font=("Arial", 10)
    )
    hard_rb.pack(side=tk.LEFT, padx=5)

    # Speed control
    speed_frame = tk.Frame(root)
    speed_frame.pack(pady=15)

    tk.Label(speed_frame, text="Initial Speed (ms):", font=("Arial", 12)).pack(side=tk.LEFT)

    speed_slider = tk.Scale(
        speed_frame,
        from_=30,
        to=200,
        orient=tk.HORIZONTAL,
        length=200,
        resolution=5
    )
    speed_slider.set(100)
    speed_slider.pack(side=tk.LEFT, padx=5)

    # Train AI button
    train_btn = tk.Button(
        root,
        text="Train AI Agent",
        command=lambda: start_training_thread(difficulty_var.get(), speed_slider.get()),
        font=("Arial", 14),
        bg="#2196F3",
        fg="white",
        padx=20,
        pady=10
    )
    train_btn.pack(pady=20)

    # Start button
    start_btn = tk.Button(
        root,
        text="START GAME",
        command=lambda: start_game(root, difficulty_var.get(), speed_slider.get()),
        font=("Arial", 14),
        bg="#2196F3",
        fg="white",
        padx=20,
        pady=10
    )
    start_btn.pack(pady=20)

    # Instructions
    tk.Label(
        root,
        text="Use arrow keys to control the snake\nEat red food to grow and score points!",
        font=("Arial", 10),
        fg="#666"
    ).pack(pady=5)

    return root

def start_training_thread(difficulty, initial_speed):
    # Map difficulties to speed factors
    if difficulty == "Easy":
        speed_factor = 0.98
    elif difficulty == "Medium":
        speed_factor = 0.96
    else:  # Hard
        speed_factor = 0.94

    def train():
        agent = AIAgent()
        episodes = 200
        for episode in range(episodes):
            game = Game()
            state = game.reset()
            done = False

            while not done:
                action = agent.get_action(state)
                next_state, reward, done = game.step(action)
                agent.remember(state, action, reward, next_state, done)
                agent.train()
                state = next_state

            if episode % 10 == 0:
                print(f"Episode {episode}, Score: {len(game.snake)-1}")
                agent.update_target_net()

        # Save trained model
        torch.save(agent.model.state_dict(), "snake_dqn.pth")
        print("Training complete! Model saved.")

    threading.Thread(target=train, daemon=True).start()

def start_game(start_menu, difficulty, initial_speed):
    if difficulty == "Easy":
        speed_factor = 0.98
    elif difficulty == "Medium":
        speed_factor = 0.96
    else:  # Hard
        speed_factor = 0.94

    start_menu.destroy()

    game_root = tk.Tk()
    game_root.bind("<Key>", lambda e: SnakeGame(game_root, initial_speed, speed_factor).on_key(e))
    SnakeGame(game_root, initial_speed, speed_factor)
    game_root.mainloop()

if __name__ == "__main__":
    start_menu = create_start_menu()
    start_menu.mainloop()
