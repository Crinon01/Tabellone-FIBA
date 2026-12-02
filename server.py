import http.server
import socketserver
import socket
import json
import os
import time
import threading

PORT = int(os.environ.get("PORT", 8080))

# Shared FIBA scoreboard state
gameState = {
    "homeName": "VIRTUS BOLOGNA",
    "guestName": "OLIMPIA MILANO",
    "homeScore": 18,
    "guestScore": 2,
    "mainTime": 576, # 9 min 36 sec
    "period": 2,
    "shotClock": 24.0,
    "homeFouls": 0,
    "guestFouls": 0,
    "homeTimeouts": 2,
    "guestTimeouts": 2,
    "possession": "none",
    "homeBg": "#12181f",
    "guestBg": "#e8ecef",
    "timerRunning": False
}

lock = threading.Lock()
listeners = []

def broadcast(payload_dict):
    global listeners
    data_bytes = b"data: " + json.dumps(payload_dict).encode('utf-8') + b"\n\n"
    dead = []
    with lock:
        for w in listeners:
            try:
                w.write(data_bytes)
                w.flush()
            except Exception:
                dead.append(w)
        for d in dead:
            if d in listeners:
                listeners.remove(d)

def background_timer():
    global gameState
    while True:
        time.sleep(1)
        with lock:
            if gameState.get("timerRunning", False):
                updated = False
                if gameState["mainTime"] > 0:
                    gameState["mainTime"] -= 1
                    updated = True
                else:
                    gameState["timerRunning"] = False
                    updated = True
                    broadcast({'action': 'siren'})

                if gameState["shotClock"] > 0:
                    gameState["shotClock"] = round(max(0.0, gameState["shotClock"] - 1.0), 1)
                    updated = True
                
                if updated:
                    broadcast({'type': 'update', 'state': gameState})

t = threading.Thread(target=background_timer, daemon=True)
t.start()

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

class ScoreboardHandler(http.server.SimpleHTTPRequestHandler):

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        if self.path == '/events':
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Connection', 'keep-alive')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with lock:
                listeners.append(self.wfile)
            try:
                with lock:
                    init_msg = b"data: " + json.dumps({'type': 'sync', 'state': gameState}).encode('utf-8') + b"\n\n"
                    self.wfile.write(init_msg)
                    self.wfile.flush()
                while True:
                    time.sleep(15)
                    with lock:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except Exception:
                with lock:
                    if self.wfile in listeners:
                        listeners.remove(self.wfile)
            return

        elif self.path == '/api/state':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with lock:
                body = json.dumps(gameState).encode('utf-8')
            self.wfile.write(body)
            return

        elif self.path == '/api/ip':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({'ip': get_local_ip(), 'port': PORT}).encode('utf-8'))
            return

        return super().do_GET()

    def do_POST(self):
        global gameState
        if self.path in ('/api/update', '/api/action'):
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            with lock:
                try:
                    data = json.loads(post_data.decode('utf-8'))
                    if 'state' in data:
                        gameState.update(data['state'])
                    if 'action' in data:
                        action = data['action']
                        if action == 'siren':
                            broadcast({'action': 'siren'})
                        elif action == 'resetShotClock':
                            gameState['shotClock'] = float(data.get('val', 24.0))
                        elif action == 'toggleTimer':
                            gameState['timerRunning'] = not gameState['timerRunning']
                except Exception as e:
                    print("Error parsing POST json:", e)

            broadcast({'type': 'update', 'state': gameState})

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with lock:
                resp = json.dumps({'status': 'ok', 'state': gameState}).encode('utf-8')
            self.wfile.write(resp)
            return

class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True

if __name__ == '__main__':
    local_ip = get_local_ip()
    print("=" * 60)
    print("   TABELLONE SEGNAPUNTI BASKETBALL FIBA - CLOUD & LOCAL SERVER")
    print("=" * 60)
    print(f" Porta: {PORT}")
    print(f" HDMI Spettatori -> http://localhost:{PORT}#display")
    print(f" Wi-Fi / Mobile  -> http://{local_ip}:{PORT}#controller")
    print("=" * 60)

    with ThreadingTCPServer(("0.0.0.0", PORT), ScoreboardHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer arrestato.")
