#!/usr/bin/env python3
"""
멀티플레이어 스네이크 게임 서버
- 소켓을 통해 여러 명의 동시 플레이어 지원
- 플레이어 간 충돌 가능 (충돌 시 사망)
- 큰 맵 크기 (40x30)
- 균형 잡힌 속도와 난이도
"""

import socket
import threading
import random
import time
import json
from dataclasses import dataclass, asdict
from typing import List, Dict, Tuple, Optional
from enum import IntEnum

# ==================== 설정 (Configuration) ====================
class Config:
    """게임 설정 상수들"""
    HOST = '0.0.0.0'              # 서버 바인딩 주소 (모든 인터페이스에서 수신)
    PORT = 65432                   # 서버 포트 번호
    MAP_WIDTH = 40                 # 맵 너비 (그리드 단위)
    MAP_HEIGHT = 30                # 맵 높이 (그리드 단위)
    INITIAL_SNAKE_LENGTH = 3       # 뱀의 초기 길이
    BASE_SPEED = 0.15              # 기본 속도 (초당 이동, 값이 작을수록 빠름)
    SPEED_DECREMENT = 0.002        # 사과를 먹을 때마다 속도가 빨라지는 양
    MIN_SPEED = 0.05               # 최대 속도 제한 (더 이상 빨라지지 않음)
    FOOD_COUNT = 5                 # 맵에 항상 유지될 사과 개수
    BUFFER_SIZE = 1024             # 소켓 버퍼 크기

# ==================== 데이터 구조 (Data Structures) ====================
class Direction(IntEnum):
    """뱀의 이동 방향을 나타내는 열거형"""
    UP = 0      # 위
    DOWN = 1    # 아래
    LEFT = 2    # 왼쪽
    RIGHT = 3   # 오른쪽

@dataclass
class Position:
    """2D 좌표를 나타내는 데이터 클래스"""
    x: int  # X 좌표 (가로)
    y: int  # Y 좌표 (세로)
    
    def __eq__(self, other):
        """좌표 비교 연산자 오버로딩"""
        if not isinstance(other, Position):
            return False
        return self.x == other.x and self.y == other.y
    
    def __hash__(self):
        """해시 함수 - 집합 (set) 이나 딕셔너리 키로 사용할 수 있게 함"""
        return hash((self.x, self.y))

@dataclass
class Snake:
    """뱀 객체를 나타내는 데이터 클래스"""
    player_id: int              # 플레이어 고유 ID
    body: List[Position]        # 뱀 몸체의 좌표 리스트 (인덱스 0 이 머리)
    direction: Direction        # 현재 이동 방향
    alive: bool = True          # 생존 여부
    score: int = 0              # 점수
    color: str = ""             # 뱀 색상 (렌더링용)
    
    def get_head(self) -> Position:
        """뱀의 머리 위치 반환"""
        return self.body[0]
    
    def move(self) -> Position:
        """현재 방향으로 이동한 새로운 머리 위치 계산"""
        head = self.get_head()
        if self.direction == Direction.UP:
            new_head = Position(head.x, head.y - 1)
        elif self.direction == Direction.DOWN:
            new_head = Position(head.x, head.y + 1)
        elif self.direction == Direction.LEFT:
            new_head = Position(head.x - 1, head.y)
        elif self.direction == Direction.RIGHT:
            new_head = Position(head.x + 1, head.y)
        return new_head
    
    def grow(self):
        """뱀 성장 처리 - 실제로는 꼬리를 제거하지 않아 길이가 늘어남"""
        pass  # 성장은 꼬리를 pop 하지 않음으로써 처리됨
    
    def to_dict(self) -> dict:
        """클라이언트에 전송할 딕셔너리 형태로 변환"""
        return {
            'player_id': self.player_id,
            'body': [(pos.x, pos.y) for pos in self.body],
            'direction': self.direction.value,
            'alive': self.alive,
            'score': self.score,
            'color': self.color
        }

# ==================== 게임 상태 (Game State) ====================
class GameState:
    """전체 게임 상태를 관리하는 클래스 - 모든 뱀과 사과 정보 보유"""
    def __init__(self):
        self.snakes: Dict[int, Snake] = {}      # 플레이어 ID 별 뱀 객체 저장
        self.foods: List[Position] = []         # 사과 위치 리스트
        self.lock = threading.Lock()            # 멀티스레드 접근 제어를 위한 락
        self.game_running = False               # 게임 실행 여부
        self.player_counter = 0                 # 플레이어 ID 발급용 카운터
        # 각 플레이어에게 할당할 색상 목록 (12 가지 색상)
        self.colors = [
            '#FF0000', '#00FF00', '#0000FF', '#FFFF00', 
            '#FF00FF', '#00FFFF', '#FFA500', '#800080',
            '#008000', '#000080', '#808000', '#800000'
        ]
    
    def add_player(self) -> Tuple[int, Snake]:
        """새 플레이어를 게임에 추가하고 초기 뱀 생성"""
        with self.lock:
            self.player_counter += 1
            player_id = self.player_counter
            
            # 다른 뱀들과 떨어진 안전한 스폰 위치 찾기
            spawn_positions = self._get_safe_spawn_positions()
            if not spawn_positions:
                spawn_pos = Position(5, 5)  # 대체 위치 (안전한 곳이 없을 때)
            else:
                spawn_pos = random.choice(spawn_positions)
            
            # 뱀 생성 - 초기 길이는 3, 오른쪽으로伸びるように
            color = self.colors[(player_id - 1) % len(self.colors)]
            body = [spawn_pos]
            for i in range(1, Config.INITIAL_SNAKE_LENGTH):
                # 머리를 기준으로 오른쪽에 몸체 생성
                body.append(Position(spawn_pos.x + i, spawn_pos.y))
            
            snake = Snake(
                player_id=player_id,
                body=body,
                direction=Direction.LEFT,  # 초기 이동 방향: 왼쪽
                color=color
            )
            
            self.snakes[player_id] = snake
            
            # 사과가 부족하면 보충
            self._ensure_food()
            
            return player_id, snake
    
    def _get_safe_spawn_positions(self) -> List[Position]:
        """다른 뱀과 겹치지 않는 안전한 스폰 위치들 반환"""
        safe_positions = []
        margin = 5  # 맵 가장자리에서 5 칸 떨어진 내부만 사용
        
        for x in range(margin, Config.MAP_WIDTH - margin):
            for y in range(margin, Config.MAP_HEIGHT - margin):
                pos = Position(x, y)
                if not self._is_position_occupied(pos):
                    safe_positions.append(pos)
        
        return safe_positions
    
    def _is_position_occupied(self, pos: Position) -> bool:
        """주어진 위치가 어떤 뱀의 몸체에 차지되어 있는지 확인"""
        for snake in self.snakes.values():
            if snake.alive:
                if pos in snake.body:
                    return True
        return False
    
    def _ensure_food(self):
        """사과 개수가 설정값보다 적으면 새로운 사과 생성"""
        while len(self.foods) < Config.FOOD_COUNT:
            food_pos = self._generate_food_position()
            if food_pos:
                self.foods.append(food_pos)
    
    def _generate_food_position(self) -> Optional[Position]:
        """뱀이나 다른 사과와 겹치지 않는 무작위 사과 위치 생성"""
        max_attempts = 100  # 최대 시도 횟수
        for _ in range(max_attempts):
            pos = Position(
                random.randint(0, Config.MAP_WIDTH - 1),
                random.randint(0, Config.MAP_HEIGHT - 1)
            )
            # 뱀 몸체에도, 다른 사과에도 겹치지 않아야 함
            if not self._is_position_occupied(pos) and pos not in self.foods:
                return pos
        return None  # 적절한 위치를 찾지 못함
    
    def update_snake_direction(self, player_id: int, direction: Direction):
        """플레이어의 뱀 방향 변경 (180 도 회전 방지)"""
        with self.lock:
            if player_id not in self.snakes:
                return
            
            snake = self.snakes[player_id]
            if not snake.alive:
                return
            
            # 반대 방향 매핑 - 180 도 회전을 막기 위해 사용
            opposite = {
                Direction.UP: Direction.DOWN,
                Direction.DOWN: Direction.UP,
                Direction.LEFT: Direction.RIGHT,
                Direction.RIGHT: Direction.LEFT
            }
            
            # 현재 방향의 반대 방향으로만 아니면 방향 변경 허용
            if opposite.get(direction) != snake.direction:
                snake.direction = direction
    
    def game_loop(self):
        """메인 게임 루프 - 모든 뱀을 동시에 이동시키고 충돌 처리"""
        speed = Config.BASE_SPEED  # 현재 게임 속도
        
        while self.game_running:
            start_time = time.time()  # 프레임 시작 시간 기록
            
            with self.lock:
                deaths = []  # 사망한 플레이어 ID 목록
                
                # 모든 뱀에 대해 처리
                for player_id, snake in self.snakes.items():
                    if not snake.alive:
                        continue
                    
                    # 새로운 머리 위치 계산
                    new_head = snake.move()
                    
                    # 1. 벽 충돌 확인
                    if (new_head.x < 0 or new_head.x >= Config.MAP_WIDTH or
                        new_head.y < 0 or new_head.y >= Config.MAP_HEIGHT):
                        deaths.append(player_id)
                        continue
                    
                    # 2. 다른 뱀 (또는 자신) 과의 충돌 확인
                    collision = False
                    for other_id, other_snake in self.snakes.items():
                        if not other_snake.alive:
                            continue
                        
                        # 자신과의 충돌 체크 시에는 꼬리를 제외 (꼬리는 곧 이동하므로)
                        check_body = other_snake.body[:-1] if other_id == player_id else other_snake.body
                        
                        # 몸체 충돌 확인
                        if new_head in check_body:
                            deaths.append(player_id)
                            collision = True
                            break
                        
                        # 머리끼리 충돌 확인 (서로 파괴)
                        if new_head == other_snake.get_head() and other_id != player_id:
                            # 둘 다 사망 처리
                            deaths.append(player_id)
                            deaths.append(other_id)
                            collision = True
                            break
                    
                    if collision:
                        continue
                    
                    # 뱀 이동 - 새 머리 추가
                    snake.body.insert(0, new_head)
                    
                    # 3. 사과 먹었는지 확인
                    ate_food = False
                    for food in self.foods:
                        if new_head == food:
                            snake.score += 10  # 점수 증가
                            ate_food = True
                            self.foods.remove(food)  # 사과 제거
                            break
                    
                    if not ate_food:
                        # 사과를 안 먹었으면 꼬리 제거 (길이 유지)
                        snake.body.pop()
                    else:
                        # 사과를 먹었으면 꼬리 제거 안 함 (길이 증가!)
                        # 그리고 속도 약간 증가
                        speed = max(Config.MIN_SPEED, speed - Config.SPEED_DECREMENT)
                
                # 사망 처리
                for player_id in set(deaths):
                    if player_id in self.snakes:
                        self.snakes[player_id].alive = False
                
                # 사과 다시 채우기
                self._ensure_food()
            
            # 경과 시간 계산 및 속도 조절
            elapsed = time.time() - start_time
            sleep_time = max(0, speed - elapsed)
            time.sleep(sleep_time)
    
    def get_game_state(self) -> dict:
        """클라이언트에 전송할 현재 게임 상태 반환"""
        with self.lock:
            return {
                'snakes': {pid: snake.to_dict() for pid, snake in self.snakes.items()},
                'foods': [(f.x, f.y) for f in self.foods],
                'map_width': Config.MAP_WIDTH,
                'map_height': Config.MAP_HEIGHT
            }
    
    def get_leaderboard(self) -> List[dict]:
        """점수순으로 정렬된 리더보드 반환"""
        with self.lock:
            sorted_snakes = sorted(
                self.snakes.values(),
                key=lambda s: s.score,
                reverse=True
            )
            return [
                {'player_id': s.player_id, 'score': s.score, 'alive': s.alive}
                for s in sorted_snakes
            ]

# ==================== 클라이언트 처리기 (Client Handler) ====================
class ClientHandler(threading.Thread):
    """각 클라이언트 (플레이어) 와의 연결을 처리하는 스레드"""
    def __init__(self, conn: socket.socket, addr: Tuple, game_state: GameState):
        super().__init__()
        self.conn = conn                  # 클라이언트 소켓
        self.addr = addr                  # 클라이언트 주소
        self.game_state = game_state      # 공유 게임 상태
        self.player_id: Optional[int] = None  # 이 클라이언트의 플레이어 ID
        self.running = True               # 스레드 실행 여부
    
    def run(self):
        """클라이언트 스레드 메인 루프"""
        try:
            # 게임에 플레이어 추가
            self.player_id, snake = self.game_state.add_player()
            print(f"Player {self.player_id} connected from {self.addr}")
            
            # 초기 상태 전송 (환영 메시지)
            self.send_data({
                'type': 'welcome',
                'player_id': self.player_id,
                'snake': snake.to_dict(),
                'map_width': Config.MAP_WIDTH,
                'map_height': Config.MAP_HEIGHT
            })
            
            # 입력 수신용 스레드 시작
            input_thread = threading.Thread(target=self.handle_input, daemon=True)
            input_thread.start()
            
            # 게임 업데이트를 클라이언트에 지속적으로 전송
            while self.running and self.game_state.game_running:
                game_data = self.game_state.get_game_state()
                game_data['type'] = 'game_update'
                game_data['leaderboard'] = self.game_state.get_leaderboard()
                self.send_data(game_data)
                time.sleep(0.05)  # 초당 20 회 업데이트 (20 FPS)
            
            # 게임 오버 시 최종 상태 전송
            if self.game_state.get_game_state():
                final_data = self.game_state.get_game_state()
                final_data['type'] = 'game_over'
                final_data['leaderboard'] = self.game_state.get_leaderboard()
                self.send_data(final_data)
                
        except Exception as e:
            print(f"Error with player {self.player_id}: {e}")
        finally:
            self.cleanup()
    
    def handle_input(self):
        """클라이언트로부터 명령어를 수신하여 처리"""
        try:
            while self.running:
                data = self.conn.recv(Config.BUFFER_SIZE)
                if not data:
                    break
                
                try:
                    command = json.loads(data.decode())
                    cmd_type = command.get('type')
                    
                    if cmd_type == 'direction':
                        # 방향 변경 명령
                        direction = Direction(command.get('value'))
                        self.game_state.update_snake_direction(self.player_id, direction)
                    elif cmd_type == 'disconnect':
                        # 연결 종료 명령
                        self.running = False
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            print(f"Input error for player {self.player_id}: {e}")
        finally:
            self.running = False
    
    def send_data(self, data: dict):
        """클라이언트에 데이터 전송"""
        try:
            self.conn.sendall(json.dumps(data).encode())
        except Exception as e:
            print(f"Send error for player {self.player_id}: {e}")
            self.running = False
    
    def cleanup(self):
        """클라이언트 연결 정리"""
        try:
            self.conn.close()
        except:
            pass
        print(f"Player {self.player_id} disconnected")

# ==================== 서버 (Server) ====================
class SnakeServer:
    """멀티플레이어 스네이크 게임 서버"""
    def __init__(self):
        self.game_state = GameState()         # 게임 상태 객체
        self.server_socket: Optional[socket.socket] = None  # 서버 소켓
        self.clients: List[ClientHandler] = []  # 연결된 클라이언트 처리기 목록
    
    def start(self):
        """서버 시작 - 소켓 생성, 바인딩, 리스닝"""
        # TCP 소켓 생성
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # 소켓 옵션: 포트 재사용 허용 (서버 재시작 시 유용)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # 주소와 포트 바인딩
        self.server_socket.bind((Config.HOST, Config.PORT))
        # 최대 5 개까지 대기열 허용
        self.server_socket.listen(5)
        
        print(f"🐍 멀티플레이어 스네이크 서버 시작")
        print(f"📍 수신 중: {Config.HOST}:{Config.PORT}")
        print(f"🗺️  맵 크기: {Config.MAP_WIDTH}x{Config.MAP_HEIGHT}")
        print(f"⚡ 기본 속도: {Config.BASE_SPEED}초/이동")
        print(f"🍎 사과 개수: {Config.FOOD_COUNT}")
        print(f"\n플레이어 대기 중...")
        
        # 게임 루프를 별도 스레드에서 실행
        self.game_state.game_running = True
        game_thread = threading.Thread(target=self.game_state.game_loop, daemon=True)
        game_thread.start()
        
        # 클라이언트 연결 수락 무한 루프
        try:
            while True:
                # 새로운 연결 대기 (블로킹)
                conn, addr = self.server_socket.accept()
                # 새 클라이언트 처리기 생성 및 시작
                handler = ClientHandler(conn, addr, self.game_state)
                handler.start()
                self.clients.append(handler)
        except KeyboardInterrupt:
            print("\n서버 종료 중...")
        finally:
            self.shutdown()
    
    def shutdown(self):
        """서버 종료 처리"""
        self.game_state.game_running = False
        if self.server_socket:
            self.server_socket.close()
        print("서버가 중지되었습니다")

if __name__ == "__main__":
    server = SnakeServer()
    server.start()
