#!/usr/bin/env python3
"""Serve report.html on port 9090 (or custom port as argument).
Requests for /report.html rebuild it from results/ on every visit."""
import http.server, os, sys

port = int(sys.argv[1]) if len(sys.argv) > 1 else 9090
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Import report builder
import report


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ('/report.html', '/report.html/', '/'):
            try:
                offers = report.load_offers()
                html_content = report.build_html(offers)
                body = html_content.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                print(f'Rebuilt report.html ({len(offers)} offers)')
            except Exception as e:
                self.send_error(500, f'Report build failed: {e}')
        else:
            super().do_GET()


print(f'Serving on http://0.0.0.0:{port}')
print('Requests to /report.html will rebuild from results/ each time')
http.server.HTTPServer(('0.0.0.0', port), Handler).serve_forever()
