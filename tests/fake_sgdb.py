"""Faux serveur SteamGridDB (API v2) pour les tests : http://127.0.0.1:<port>/api/v2, images PNG générées.

Recherche : « Kingdom Quest » -> deux jeux (le second est le bon : le launcher doit trier par ressemblance),
« Neon Rally » -> aucun ; autres titres -> un jeu. Chaque jeu a 2 jaquettes carrées, 1 portrait, 2 fonds.
Clé attendue : « testkey » (sinon 401). `requests` garde les chemins demandés.
"""
import io
import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pygame

KEY = "testkey"
GAMES = {"kingdom quest": [{"id": 101, "name": "Kingdom Quest II"}, {"id": 100, "name": "Kingdom Quest"}],
         "neon rally": []}


def png(name, size):
    s = pygame.Surface(size)
    h = sum(map(ord, name))
    s.fill(((h * 37) % 200 + 30, (h * 91) % 200 + 30, (h * 53) % 200 + 30))
    pygame.draw.rect(s, (255, 255, 255), s.get_rect().inflate(-size[0] // 5, -size[1] // 5), max(2, size[0] // 40))
    buf = io.BytesIO()
    pygame.image.save(s, buf, "x.png")
    return buf.getvalue()


class Server:
    def __init__(self):
        self.requests = []
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, code, body, ctype="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                srv.requests.append(self.path)
                if u.path.startswith("/img/"):
                    name = u.path[5:-4]
                    size = (600, 900) if "portrait" in name else (960, 310) if "hero" in name else (512, 512)
                    return self.send(200, png(name, size), "image/png")
                if self.headers.get("Authorization") != "Bearer " + KEY:
                    return self.send(401, b'{"success":false,"errors":["Unauthorized"]}')
                parts = u.path.split("/")[3:]          # /api/v2/<...>
                base = f"http://127.0.0.1:{srv.port}/img/"
                if parts[:2] == ["search", "autocomplete"]:
                    term = urllib.parse.unquote(parts[2]).lower()
                    data = GAMES.get(term, [{"id": 300 + len(term), "name": term.title()}])
                elif parts[:2] == ["grids", "game"]:
                    gid = parts[2]
                    q = urllib.parse.parse_qs(u.query)
                    if "600x900" in q.get("dimensions", [""])[0]:
                        data = [{"id": 1, "url": f"{base}portrait-{gid}-0.png"}]
                    else:
                        data = [{"id": i, "url": f"{base}grid-{gid}-{i}.png"} for i in range(2)]
                elif parts[:2] == ["heroes", "game"]:
                    data = [{"id": i, "url": f"{base}hero-{parts[2]}-{i}.png"} for i in range(2)]
                else:
                    return self.send(404, b'{"success":false}')
                self.send(200, json.dumps({"success": True, "data": data}).encode())

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/api/v2"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def api_calls(self):
        return [r for r in self.requests if not r.startswith("/img/")]

    def stop(self):
        self.httpd.shutdown()
