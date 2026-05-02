#!/usr/bin/env python3
"""
멀티플레이어 스네이크 게임 클라이언트
- 소켓을 통해 서버에 연결
- curses 라이브러리로 터미널 기반 렌더링
- 키보드 조작 지원 (화살표 키 또는 WASD)
- 리더보드 및 다른 플레이어 표시
"""

import socket
import threading
import json
import curses
import sys
from typing import Optional, Dict, List

# ==================== 설정 (Configuration) ====================
class Config:
    """클라이언트 설정 상수들"""
    SERVER_HOST = 'localhost'  # 서버 주소 (로컬호스트)
    SERVER_PORT = 65432        # 서버 포트 번호
    BUFFER_SIZE = 4096         # 소켓 버퍼 크기

# ==================== 게임 렌더러 (Game Renderer) ====================
class GameRenderer:
    """터미널에서 게임을 렌더링하는 클래스 - curses 라이브러리 사용"""
    def __init__(self, stdscr):
        self.stdscr = stdscr          # curses 화면 객체
        self.map_width = 40           # 맵 너비
        self.map_height = 30          # 맵 높이
        self.player_id: Optional[int] = None  # 내 플레이어 ID
        self.snakes: Dict = {}        # 모든 뱀 정보
        self.foods: List = []         # 사과 위치들
        self.leaderboard: List = []   # 리더보드
        self.running = True           # 렌더러 실행 여부
        self.message = ""             # 상태 메시지
        
        # curses 설정
        curses.curs_set(0)  # 커서 숨기기
        self.stdscr.nodelay(1)  # 논블로킹 입력 (getch 가 바로 반환됨)
        self.stdscr.timeout(50)  # 50ms 타임아웃 (초당 20 회 입력 체크)
        
        # 색상 초기화
        if curses.has_colors():
            curses.start_color()
            curses.use_default_colors()
            # 색상 쌍 정의 (번호, 글자색, 배경색)
            curses.init_pair(1, curses.COLOR_RED, -1)      # 빨강
            curses.init_pair(2, curses.COLOR_GREEN, -1)    # 초록
            curses.init_pair(3, curses.COLOR_BLUE, -1)     # 파랑
            curses.init_pair(4, curses.COLOR_YELLOW, -1)   # 노랑
            curses.init_pair(5, curses.COLOR_MAGENTA, -1)  # 마젠타
            curses.init_pair(6, curses.COLOR_CYAN, -1)     # 시안
            curses.init_pair(7, curses.COLOR_WHITE, -1)    # 흰색
            curses.init_pair(8, curses.COLOR_BLACK, curses.COLOR_WHITE)  # 검정/흰색 (테두리용)
    
    def draw(self):
        """현재 게임 상태를 화면에 그리기"""
        self.stdscr.clear()  # 화면 지우기
        
        # 맵을 화면 중앙에 배치하기 위한 오프셋 계산
        max_y, max_x = self.stdscr.getmaxyx()
        offset_x = 2  # 왼쪽 여백
        offset_y = 1  # 위쪽 여백
        
        # 테두리 그리기 (세로선)
        for y in range(self.map_height + 2):
            try:
                self.stdscr.addch(offset_y + y, offset_x - 1, '|', curses.color_pair(8))
                self.stdscr.addch(offset_y + y, offset_x + self.map_width, '|', curses.color_pair(8))
            except curses.error:
                pass  # 화면 밖일 경우 무시
        
        # 테두리 그리기 (가로선)
        for x in range(self.map_width + 2):
            try:
                self.stdscr.addch(offset_y - 1, offset_x + x, '-', curses.color_pair(8))
                self.stdscr.addch(offset_y + self.map_height, offset_x + x, '-', curses.color_pair(8))
            except curses.error:
                pass
        
        # 사과 그리기 (● 기호, 노란색)
        for food in self.foods:
            fx, fy = food
            try:
                self.stdscr.addstr(offset_y + fy, offset_x + fx, '●', curses.color_pair(4))
            except curses.error:
                pass
        
        # 뱀들 그리기
        color_map = {
            0: curses.color_pair(1),  # 빨강
            1: curses.color_pair(2),  # 초록
            2: curses.color_pair(3),  # 파랑
            3: curses.color_pair(4),  # 노랑
            4: curses.color_pair(5),  # 마젠타
            5: curses.color_pair(6),  # 시안
            6: curses.color_pair(7),  # 흰색
            7: curses.color_pair(1),
            8: curses.color_pair(2),
            9: curses.color_pair(3),
            10: curses.color_pair(4),
            11: curses.color_pair(5),
        }
        
        for pid, snake in self.snakes.items():
            if not snake.get('alive', True):
                continue  # 죽은 뱀은 그리지 않음
            
            # 플레이어 ID 에 따라 색상 할당
            color_idx = (pid - 1) % len(color_map)
            color = color_map.get(color_idx, curses.color_pair(7))
            
            # 현재 플레이어가 맞는지 확인
            is_player = (pid == self.player_id)
            
            body = snake.get('body', [])
            for i, pos in enumerate(body):
                px, py = pos
                try:
                    if i == 0:  # 머리
                        # 내 뱀은 '@', 다른 뱀은 'O' 로 표시
                        char = '@' if is_player else 'O'
                        attr = color | curses.A_BOLD  # 굵게 표시
                    else:  # 몸통
                        char = 'o'
                        attr = color
                    
                    self.stdscr.addstr(offset_y + py, offset_x + px, char, attr)
                except curses.error:
                    pass
        
        # UI 패널 오른쪽에 표시
        ui_x = offset_x + self.map_width + 3
        
        # 제목 및 플레이어 ID
        try:
            self.stdscr.addstr(1, ui_x, "🐍 SNAKE GAME", curses.A_BOLD)
            self.stdscr.addstr(2, ui_x, f"Player ID: {self.player_id}", curses.color_pair(3))
        except curses.error:
            pass
        
        # 리더보드 표시 (상위 5 명)
        try:
            self.stdscr.addstr(4, ui_x, "🏆 LEADERBOARD", curses.A_BOLD | curses.color_pair(4))
            for i, entry in enumerate(self.leaderboard[:5]):
                pid = entry['player_id']
                score = entry['score']
                alive = entry['alive']
                status = "💀" if not alive else "✓"  # 사망 여부 표시
                
                # 내 플레이어인지 확인하여 마커 표시
                marker = ">>>" if pid == self.player_id else "   "
                line = f"{marker} P{pid}: {score} {status}"
                
                if pid == self.player_id:
                    attr = curses.A_BOLD | curses.color_pair(2)  # 내 정보는 초록색 굵게
                else:
                    attr = curses.color_pair(7)
                
                self.stdscr.addstr(5 + i, ui_x, line, attr)
        except curses.error:
            pass
        
        # 조작법 안내
        try:
            self.stdscr.addstr(12, ui_x, "CONTROLS:", curses.A_BOLD)
            self.stdscr.addstr(13, ui_x, "↑/W - Up")
            self.stdscr.addstr(14, ui_x, "↓/S - Down")
            self.stdscr.addstr(15, ui_x, "←/A - Left")
            self.stdscr.addstr(16, ui_x, "→/D - Right")
            self.stdscr.addstr(17, ui_x, "Q - Quit")
        except curses.error:
            pass
        
        # 상태 메시지 표시
        if self.message:
            try:
                self.stdscr.addstr(19, ui_x, self.message[:25], curses.color_pair(4))
            except curses.error:
                pass
        
        # 플레이어 수 표시
        alive_count = sum(1 for s in self.snakes.values() if s.get('alive', False))
        total_count = len(self.snakes)
        try:
            self.stdscr.addstr(21, ui_x, f"Players: {alive_count}/{total_count}")
        except curses.error:
            pass
        
        self.stdscr.refresh()  # 화면 갱신
    
    def handle_input(self) -> Optional[dict]:
        """키보드 입력 처리 - 방향 변경 또는 종료"""
        try:
            key = self.stdscr.getch()  # 키 입력 받기 (논블로킹)
            
            if key == ord('q') or key == ord('Q'):
                return {'type': 'disconnect'}  # 종료 명령
            elif key in [curses.KEY_UP, ord('w'), ord('W')]:
                return {'type': 'direction', 'value': 0}  # 위
            elif key in [curses.KEY_DOWN, ord('s'), ord('S')]:
                return {'type': 'direction', 'value': 1}  # 아래
            elif key in [curses.KEY_LEFT, ord('a'), ord('A')]:
                return {'type': 'direction', 'value': 2}  # 왼쪽
            elif key in [curses.KEY_RIGHT, ord('d'), ord('D')]:
                return {'type': 'direction', 'value': 3}  # 오른쪽
        except:
            pass
        
        return None  # 입력 없음
    
    def update_state(self, data: dict):
        """서버로부터 받은 데이터로 게임 상태 업데이트"""
        if data.get('type') == 'welcome':
            # 서버 연결 성공, 내 플레이어 ID 받기
            self.player_id = data['player_id']
            self.map_width = data.get('map_width', 40)
            self.map_height = data.get('map_height', 30)
            self.message = "Game Started!"
        elif data.get('type') == 'game_update':
            # 게임 상태 업데이트
            self.snakes = data.get('snakes', {})
            self.foods = data.get('foods', [])
            self.leaderboard = data.get('leaderboard', [])
        elif data.get('type') == 'game_over':
            # 게임 오버
            self.snakes = data.get('snakes', {})
            self.leaderboard = data.get('leaderboard', [])
            my_snake = self.snakes.get(self.player_id, {})
            if my_snake and not my_snake.get('alive', True):
                self.message = "💀 YOU DIED!"  # 내가 죽음
            else:
                self.message = "Game Over!"

# ==================== 클라이언트 (Client) ====================
class SnakeClient:
    """멀티플레이어 스네이크 게임 클라이언트"""
    def __init__(self, host: str, port: int):
        self.host = host                  # 서버 주소
        self.port = port                  # 서버 포트
        self.socket: Optional[socket.socket] = None  # 소켓 객체
        self.renderer: Optional[GameRenderer] = None  # 렌더러 객체
        self.running = True               # 클라이언트 실행 여부
    
    def connect(self):
        """서버에 연결 시도"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.socket.connect((self.host, self.port))
            print(f"서버에 연결됨: {self.host}:{self.port}")
            return True
        except ConnectionRefusedError:
            print(f"❌ 서버에 연결할 수 없음: {self.host}:{self.port}")
            print("서버가 실행 중인지 확인하세요: python snake_server.py")
            return False
        except Exception as e:
            print(f"❌ 연결 오류: {e}")
            return False
    
    def send_command(self, command: dict):
        """서버에 명령어 전송"""
        try:
            self.socket.sendall(json.dumps(command).encode())
        except Exception as e:
            print(f"전송 오류: {e}")
            self.running = False
    
    def receive_updates(self):
        """서버로부터 게임 업데이트 수신 - 별도 스레드에서 실행"""
        buffer = ""
        while self.running:
            try:
                data = self.socket.recv(Config.BUFFER_SIZE)
                if not data:
                    break
                
                buffer += data.decode()
                
                # 완전한 메시지 처리 (줄바꿈 기준)
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    if line.strip():
                        try:
                            game_data = json.loads(line)
                            if self.renderer:
                                self.renderer.update_state(game_data)
                        except json.JSONDecodeError:
                            pass
            except Exception as e:
                print(f"수신 오류: {e}")
                break
        
        self.running = False
    
    def run(self, stdscr):
        """클라이언트 메인 루프 - curses 화면 객체 전달받음"""
        self.renderer = GameRenderer(stdscr)
        
        # 서버 연결 시도
        if not self.connect():
            self.renderer.message = "Connection Failed!"
            self.renderer.draw()
            stdscr.getch()
            return
        
        # 서버 데이터 수신용 스레드 시작
        recv_thread = threading.Thread(target=self.receive_updates, daemon=True)
        recv_thread.start()
        
        # 메인 게임 루프
        last_input_time = 0
        input_delay = 0.05  # 입력 간격 제한 (너무 빠른 입력 방지)
        
        while self.running and self.renderer.running:
            import time
            current_time = time.time()
            
            # 입력 처리 (일정 간격마다만)
            if current_time - last_input_time > input_delay:
                command = self.renderer.handle_input()
                if command:
                    self.send_command(command)
                    if command.get('type') == 'disconnect':
                        break
                    last_input_time = current_time
            
            # 화면 렌더링
            self.renderer.draw()
            
            time.sleep(0.03)  # 초당 약 30 프레임 렌더링
        
        # 정리
        try:
            self.socket.close()
        except:
            pass

def main(stdscr):
    """curses 를 위한 메인 함수 래퍼"""
    client = SnakeClient(Config.SERVER_HOST, Config.SERVER_PORT)
    client.run(stdscr)

if __name__ == "__main__":
    print("🐍 멀티플레이어 스네이크 클라이언트")
    print(f"서버 주소: {Config.SERVER_HOST}:{Config.SERVER_PORT}")
    print("종료하려면 Ctrl+C 를 누르세요\n")
    
    try:
        curses.wrapper(main)  # curses 초기화 및 메인 함수 실행
    except KeyboardInterrupt:
        print("\nGoodbye!")
    except Exception as e:
        print(f"오류: {e}")
        print("서버가 먼저 실행 중인지 확인하세요!")
