import http.server
import socketserver
import socket
import json
import os
import time
import threading

PORT = int(os.environ.get("PORT", 8080))

# Stato iniziale condiviso del tabellone FIBA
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

# Master Clock in background per far scorrere il tempo sul server cloud
def timer_thread_func():
    global gameState
    while True:
        time.sleep(1)
        with lock:
            if gameState["timerRunning"]:
                if gameState["mainTime"] > 0:
                    gameState["mainTime"] -= 1
                else:
                    gameState["timerRunning"] = False

                if gameState["shotClock"] > 0:
                    gameState["shotClock"] = max(0.0, round(gameState["shotClock"] - 1.0, 1))

t = threading.Thread(target=timer_thread_func, daemon=True)
t.start()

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
                    init_payload = f"data: {json.dumps({'type': 'sync', 'state': gameState})}

".encode('utf-8')
                    self.wfile.write(init_payload)
                    self.wfile.flush()
                except Exception:
                    if self.wfile in listeners:
                        listeners.remove(self.wfile)
                    return

            try:
                while True:
                    time.sleep(15)
                    with lock:
                        ping = f": keepalive

".encode('utf-8')
                        self.wfile.write(ping)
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
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            with lock:
                payload = json.dumps(gameState).encode('utf-8')
            self.wfile.write(payload)
            return

        return super().do_GET()

    def do_POST(self):
        global gameState, listeners
        if self.path in ('/api/update', '/api/action'):
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            with lock:
                try:
                    data = json.loads(post_data.decode('utf-8'))
                    if 'state' in data:
                        gameState.update(data['state'])
                except Exception as e:
                    pass

                broadcast_payload = b"data: " + json.dumps({'type': 'update', 'state': gameState}).encode('utf-8') + b"

"
                dead = []
                for w in listeners:
                    try:
                        w.write(broadcast_payload)
                        w.flush()
                    except Exception:
                        dead.append(w)
                for d in dead:
                    if d in listeners:
                        listeners.remove(d)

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
    print("=" * 60)
    print("   TABELLONE SEGNAPUNTI BASKETBALL FIBA - SERVER CLOUD & LOCALE")
    print("=" * 60)
    print(f" Server avviato con successo sulla porta {PORT}")
    print(" Accesso Spettatori: /#display")
    print(" Accesso Admin:      /#admin (Password: 1234)")
    print("=" * 60)

    with ThreadingTCPServer(("0.0.0.0", PORT), ScoreboardHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("
Server arrestato.")
