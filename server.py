import http.server
import socketserver
import socket
import json
import os
import time
import threading

PORT = int(os.environ.get("PORT", 8080))

# Central shared state for the basketball scoreboard
gameState = {
    "homeName": "VIRTUS BOLOGNA",
    "guestName": "OLIMPIA MILANO",
    "homeScore": 18,
    "guestScore": 2,
    "mainTime": 576.0,    # 9 min 36 sec (in seconds)
    "period": 2,
    "shotClock": 24.0,    # in seconds
    "homeFouls": 0,
    "guestFouls": 0,
    "homeTimeouts": 2,
    "guestTimeouts": 2,
    "possession": "none",
    "homeBg": "#12181f",
    "guestBg": "#e8ecef",
    "timerRunning": False,
    "shotClockRunning": False,
    "lastSirenTimestamp": 0
}

state_lock = threading.Lock()
listeners = []
listeners_lock = threading.Lock()

def broadcast_event(data_dict):
    payload = f"data: {json.dumps(data_dict)}\n\n".encode('utf-8')
    with listeners_lock:
        dead = []
        for wfile in listeners:
            try:
                wfile.write(payload)
                wfile.flush()
            except Exception:
                dead.append(wfile)
        for d in dead:
            if d in listeners:
                listeners.remove(d)

def master_clock_thread():
    last_tick = time.time()
    while True:
        time.sleep(0.1)
        now = time.time()
        dt = now - last_tick
        last_tick = now
        
        should_broadcast = False
        siren_triggered = False
        
        with state_lock:
            if gameState["timerRunning"]:
                # Decrement main timer
                if gameState["mainTime"] > 0:
                    gameState["mainTime"] = max(0.0, gameState["mainTime"] - dt)
                    should_broadcast = True
                    if gameState["mainTime"] <= 0:
                        gameState["timerRunning"] = False
                        gameState["shotClockRunning"] = False
                        siren_triggered = True
                
                # Decrement shot clock
                if gameState["shotClockRunning"] and gameState["shotClock"] > 0:
                    gameState["shotClock"] = max(0.0, gameState["shotClock"] - dt)
                    should_broadcast = True
                    if gameState["shotClock"] <= 0:
                        gameState["shotClockRunning"] = False
                        siren_triggered = True

            if siren_triggered:
                gameState["lastSirenTimestamp"] = time.time()

        if siren_triggered:
            broadcast_event({"action": "siren", "state": gameState})
        elif should_broadcast:
            # Broadcast state periodically during clock tick
            broadcast_event({"type": "update", "state": gameState})

class ScoreboardHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        if self.path == '/events':
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Connection', 'keep-alive')
            self.end_headers()
            
            with state_lock:
                current_st = dict(gameState)
            
            # Send initial sync
            init_payload = f"data: {json.dumps({'type': 'sync', 'state': current_st})}\n\n".encode('utf-8')
            try:
                self.wfile.write(init_payload)
                self.wfile.flush()
            except Exception:
                return
            
            with listeners_lock:
                listeners.append(self.wfile)
            
            # Keep connection alive
            try:
                while True:
                    time.sleep(15)
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except Exception:
                with listeners_lock:
                    if self.wfile in listeners:
                        listeners.remove(self.wfile)
            return

        elif self.path == '/api/state':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            with state_lock:
                data = json.dumps(gameState).encode('utf-8')
            self.wfile.write(data)
            return

        return super().do_GET()

    def do_POST(self):
        if self.path in ('/api/update', '/api/action'):
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            siren_requested = False
            with state_lock:
                try:
                    req_data = json.loads(post_data.decode('utf-8'))
                    if 'action' in req_data and req_data['action'] == 'siren':
                        siren_requested = True
                        gameState["lastSirenTimestamp"] = time.time()
                    if 'state' in req_data:
                        for k, v in req_data['state'].items():
                            if k in gameState:
                                gameState[k] = v
                except Exception as e:
                    print("Error parsing JSON:", e)

                current_st = dict(gameState)

            if siren_requested:
                broadcast_event({"action": "siren", "state": current_st})
            else:
                broadcast_event({"type": "update", "state": current_st})

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'ok', 'state': current_st}).encode('utf-8'))
            return

class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True

if __name__ == '__main__':
    # Start background master clock thread
    clock_t = threading.Thread(target=master_clock_thread, daemon=True)
    clock_t.start()
    
    print("=" * 60)
    print("   TABELLONE SEGNAPUNTI BASKETBALL FIBA - SERVER CLOUD & LOCALE")
    print("=" * 60)
    print(f" Porta: {PORT}")
    print(f" Sito Web -> http://localhost:{PORT}")
    print(" Password Admin: 1234")
    print("=" * 60)

    with ThreadingTCPServer(("0.0.0.0", PORT), ScoreboardHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer arrestato.")
