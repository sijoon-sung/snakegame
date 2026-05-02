# 🐍 Multiplayer Snake Game

A socket-based multiplayer snake game where multiple players can compete in the same arena! Players can collide with each other, causing death. Perfect for practicing parallel processing and socket programming.

## Features

- **Multiplayer Support**: Multiple players can join the same game session
- **Player vs Player Combat**: Collide with other snakes to eliminate them
- **Large Map**: 40x30 grid for intense battles
- **Dynamic Speed**: Game speeds up as players eat food
- **Real-time Leaderboard**: Track scores of all players
- **Color-coded Snakes**: Each player has a unique color
- **Terminal-based Graphics**: Uses curses for rendering

## How to Play

### 1. Start the Server

```bash
python snake_server.py
```

The server will start listening on port 65432.

### 2. Connect Clients

In separate terminal windows, run:

```bash
python snake_client.py
```

Each client that connects becomes a new player!

### 3. Controls

| Key | Action |
|-----|--------|
| ↑ / W | Move Up |
| ↓ / S | Move Down |
| ← / A | Move Left |
| → / D | Move Right |
| Q | Quit Game |

## Game Rules

1. **Eat Food (●)**: Gain 10 points and grow longer
2. **Avoid Walls**: Hitting the wall kills you
3. **Avoid Other Snakes**: 
   - Hitting another snake's body kills you
   - Head-to-head collisions kill both players
   - You can't reverse direction (180° turn)
4. **Speed Increases**: The game gets faster as food is eaten
5. **Last Snake Standing Wins**: Survive longer than others!

## Configuration

You can modify these settings in `snake_server.py`:

```python
class Config:
    MAP_WIDTH = 40          # Map width
    MAP_HEIGHT = 30         # Map height
    INITIAL_SNAKE_LENGTH = 3
    BASE_SPEED = 0.15       # Seconds per move (lower = faster)
    SPEED_DECREMENT = 0.002 # Speed increase per food
    MIN_SPEED = 0.05        # Maximum speed cap
    FOOD_COUNT = 5          # Number of foods on map
```

## Architecture

### Server (`snake_server.py`)
- Socket server accepting multiple concurrent connections
- Thread-per-client architecture
- Centralized game state management
- Collision detection for all players
- Thread-safe operations using locks

### Client (`snake_client.py`)
- Curses-based terminal rendering
- Non-blocking keyboard input
- Real-time game state updates from server
- Leaderboard display

## Technical Highlights

- **Socket Programming**: TCP sockets for reliable communication
- **Threading**: Separate threads for each client and game loop
- **Synchronization**: Thread locks for safe state access
- **JSON Protocol**: Simple JSON messages for client-server communication
- **Curses**: Terminal graphics for cross-platform support

## Example Session

```
Terminal 1:                    Terminal 2:
$ python snake_server.py       $ python snake_client.py
🐍 Multiplayer Snake Server    🐍 Multiplayer Snake Client
📍 Listening on 0.0.0.0:65432  Connecting to localhost:65432
🗺️  Map Size: 40x30            Connected to server...
⚡ Base Speed: 0.15s
Waiting for players...
                                 [Game renders in terminal]
[Player 1 joins]
[Player 2 joins]
...
```

## Tips for Practice

This project is great for learning:

1. **Socket Programming**: See how TCP connections work
2. **Concurrency**: Multiple threads handling different clients
3. **Game State Management**: Keeping all clients synchronized
4. **Collision Detection**: Implementing game physics
5. **Protocol Design**: JSON-based message format

## Troubleshooting

**Can't connect to server?**
- Make sure the server is running first
- Check if port 65432 is available

**Display issues?**
- Ensure your terminal supports colors
- Try resizing your terminal window

**Game too fast/slow?**
- Adjust `BASE_SPEED` in the Config class

Enjoy the game! 🐍🎮
