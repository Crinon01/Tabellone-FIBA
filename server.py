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
    "shotClock": 0.0,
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

def timer_thread_fn():
    global gameState, listeners
    while True:
        time.sleep(1)
        with lock:
            if gameState.get("timerRunning", False):
                if gameState["mainTime"] > 0:
                    gameState["mainTime"] -= 1
                    if gameState["shotClock"] > 0.1:
                        gameState["shotClock"] = round(gameState["shotClock"] - 1.0, 1)
                    else:
                        gameState["shotClock"] = 0.0
                else:
                    gameState["timerRunning"] = False

                # Broadcast update
                payload = json.dumps({"type": "update", "state": gameState}).encode('utf-8')
                broadcast_bytes = b"data: " + payload + b"\n\n"
                dead = []
                for w in listeners:
                    try:
                        w.write(broadcast_bytes)
                        w.flush()
                    except Exception:
                        dead.append(w)
                for d in dead:
                    if d in listeners:
                        listeners.remove(d)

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
                    init_data = json.dumps({'type': 'sync', 'state': gameState}).encode('utf-8')
                    self.wfile.write(b"data: " + init_data + b"\n\n")
                    self.wfile.flush()
                except Exception:
                    if self.wfile in listeners:
                        listeners.remove(self.wfile)
                    return

            try:
                while True:
                    time.sleep(15)
                    with lock:
                        if self.wfile in listeners:
                            self.wfile.write(b": ping\n\n")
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
                    elif 'action' in data:
                        pass
                except Exception as e:
                    print("Error parsing POST json:", e)

                payload = json.dumps({'type': 'update', 'state': gameState}).encode('utf-8')
                broadcast_payload = b"data: " + payload + b"\n\n"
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
    t = threading.Thread(target=timer_thread_fn, daemon=True)
    t.start()
    
    print("=" * 60)
    print("   TABELLONE SEGNAPUNTI BASKETBALL FIBA - SERVER OK")
    print(f"   Porta: {PORT}")
    print("=" * 60)

    with ThreadingTCPServer(("0.0.0.0", PORT), ScoreboardHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer arrestato.")
