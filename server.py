#!/usr/bin/env python3
"""
Local web server for viewing webtoons with vertical scroll format.
"""

import json
import http.server
import socketserver
import os
from pathlib import Path
from urllib.parse import unquote, parse_qs, urlparse
import mimetypes
import html as html_escape

PORT = 8000
WEBTOONS_DIR = Path("webtoons")


class WebtoonHandler(http.server.SimpleHTTPRequestHandler):
    """Custom handler for serving webtoon content."""

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        # Check for debug mode in query params
        debug_mode = query.get('debug', ['0'])[0] == '1'

        if path == "/" or path == "":
            self.send_index()
        elif path.startswith("/webtoon/") and "/ch" not in path:
            # /webtoon/{webtoon_id} - cover page
            parts = path.split("/")
            if len(parts) >= 3:
                webtoon_id = parts[2]
                self.send_webtoon_cover(webtoon_id)
            else:
                self.send_error(404, "Webtoon not found")
        elif path.startswith("/view/"):
            # /view/{webtoon_id}/ch{N}
            parts = path.split("/")
            if len(parts) >= 4:
                webtoon_id = parts[2]
                chapter = parts[3]
                self.send_chapter_viewer(webtoon_id, chapter, debug_mode)
            else:
                self.send_error(404, "Chapter not found")
        elif path.startswith("/api/webtoons"):
            self.send_webtoons_list()
        elif path.startswith("/api/webtoon/"):
            webtoon_id = path.split("/")[3]
            self.send_webtoon_data(webtoon_id)
        else:
            # Serve static files
            super().do_GET()

    def send_index(self):
        """Send the main index page listing all webtoons."""
        webtoons = []
        for webtoon_dir in WEBTOONS_DIR.iterdir():
            if webtoon_dir.is_dir():
                webtoon_json = webtoon_dir / "webtoon.json"
                if webtoon_json.exists():
                    data = json.loads(webtoon_json.read_text())
                    chapters = []
                    for ch in data.get("chapters", []):
                        ch_dir = webtoon_dir / "assets" / "chapters" / f"ch{ch['number']}"
                        segment_count = len(list(ch_dir.glob("*.jpg"))) if ch_dir.exists() else 0
                        chapters.append({
                            "number": ch["number"],
                            "title": ch["title"],
                            "segments": segment_count
                        })
                    webtoons.append({
                        "id": data["id"],
                        "title": data["title"],
                        "premise": data.get("premise", ""),
                        "chapters": chapters
                    })

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Webtoon Viewer</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #1a1a2e;
            color: #eee;
            min-height: 100vh;
            padding: 20px;
        }}
        h1 {{ text-align: center; margin-bottom: 30px; color: #fff; }}
        .webtoons {{ max-width: 800px; margin: 0 auto; }}
        .webtoon {{
            background: #16213e;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
        }}
        .webtoon h2 {{ color: #e94560; margin-bottom: 10px; }}
        .webtoon .premise {{ color: #888; margin-bottom: 15px; font-style: italic; }}
        .chapters {{ display: flex; flex-wrap: wrap; gap: 10px; }}
        .chapter {{
            background: #0f3460;
            padding: 10px 15px;
            border-radius: 8px;
            text-decoration: none;
            color: #fff;
            transition: background 0.2s;
        }}
        .chapter:hover {{ background: #e94560; }}
        .chapter .count {{ font-size: 12px; color: #888; }}
    </style>
</head>
<body>
    <h1>Webtoon Viewer</h1>
    <div class="webtoons">
"""
        for wt in webtoons:
            total_panels = sum(ch['segments'] for ch in wt['chapters'])
            html += f"""
        <a href="/webtoon/{wt['id']}" class="webtoon">
            <h2>{wt['title']}</h2>
            <p class="premise">{wt['premise']}</p>
            <div class="webtoon-stats">
                <span class="stat-item">{len(wt['chapters'])} chapters</span>
                <span class="stat-item">{total_panels} panels</span>
            </div>
        </a>
"""
        html += """
    </div>
    <script>
        // Auto-refresh every 10 seconds to see new segments
        setTimeout(() => location.reload(), 10000);
    </script>
</body>
</html>
"""
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(html.encode())

    def send_webtoon_cover(self, webtoon_id):
        """Send the webtoon cover/introduction page."""
        webtoon_dir = WEBTOONS_DIR / webtoon_id
        webtoon_json = webtoon_dir / "webtoon.json"

        if not webtoon_json.exists():
            self.send_error(404, "Webtoon not found")
            return

        data = json.loads(webtoon_json.read_text())

        # Get cover image if exists
        cover_img = f"/webtoons/{webtoon_id}/assets/covers/series_cover.png"
        cover_exists = (webtoon_dir / "assets" / "covers" / "series_cover.png").exists()
        if not cover_exists:
            cover_exists = (webtoon_dir / "assets" / "covers" / "series_cover.jpg").exists()
            if cover_exists:
                cover_img = f"/webtoons/{webtoon_id}/assets/covers/series_cover.jpg"

        # Get first segment image as fallback cover
        fallback_cover = None
        if not cover_exists and data.get("chapters"):
            ch1 = data["chapters"][0]
            ch1_dir = webtoon_dir / "assets" / "chapters" / f"ch{ch1['number']}"
            if ch1_dir.exists():
                first_img = sorted(ch1_dir.glob("*.jpg"))
                if first_img:
                    fallback_cover = f"/webtoons/{webtoon_id}/assets/chapters/ch{ch1['number']}/{first_img[0].name}"

        # Build chapter list with stats
        chapters = []
        total_segments = 0
        for ch in data.get("chapters", []):
            ch_dir = webtoon_dir / "assets" / "chapters" / f"ch{ch['number']}"
            segment_count = len(list(ch_dir.glob("*.jpg"))) if ch_dir.exists() else 0
            total_segments += segment_count
            chapters.append({
                "number": ch["number"],
                "title": ch["title"],
                "synopsis": ch.get("synopsis", ""),
                "segments": segment_count
            })

        # Get main characters
        main_chars = [c for c in data.get("characters", []) if c.get("main")]
        supporting_chars = [c for c in data.get("characters", []) if not c.get("main")]

        genre = data.get("genre", "")
        tags = data.get("tags", [])

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{data['title']} - Webtoon</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: linear-gradient(135deg, #0f0c29 0%, #302b63 50%, #24243e 100%);
            color: #fff;
            min-height: 100vh;
        }}
        .back-link {{
            position: fixed;
            top: 20px;
            left: 20px;
            color: #e94560;
            text-decoration: none;
            font-size: 14px;
            z-index: 100;
            background: rgba(0,0,0,0.5);
            padding: 8px 16px;
            border-radius: 20px;
            transition: background 0.2s;
        }}
        .back-link:hover {{ background: rgba(233,69,96,0.3); }}

        /* Hero Section */
        .hero {{
            position: relative;
            min-height: 70vh;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
        }}
        .hero-bg {{
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-size: cover;
            background-position: center;
            filter: blur(20px) brightness(0.4);
            transform: scale(1.1);
        }}
        .hero-content {{
            position: relative;
            z-index: 1;
            display: flex;
            gap: 50px;
            max-width: 1200px;
            padding: 40px;
            align-items: center;
        }}
        .cover-image {{
            width: 300px;
            height: 450px;
            border-radius: 12px;
            object-fit: cover;
            box-shadow: 0 20px 60px rgba(0,0,0,0.5);
            border: 3px solid rgba(255,255,255,0.1);
        }}
        .hero-info {{
            max-width: 600px;
        }}
        .hero-info h1 {{
            font-family: 'Playfair Display', serif;
            font-size: 3.5rem;
            font-weight: 700;
            margin-bottom: 15px;
            line-height: 1.1;
            text-shadow: 0 4px 20px rgba(0,0,0,0.5);
        }}
        .genre-tag {{
            display: inline-block;
            background: #e94560;
            color: #fff;
            padding: 6px 16px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 20px;
        }}
        .premise {{
            font-size: 1.1rem;
            line-height: 1.7;
            color: rgba(255,255,255,0.85);
            margin-bottom: 25px;
        }}
        .stats {{
            display: flex;
            gap: 30px;
            margin-bottom: 25px;
        }}
        .stat {{
            text-align: center;
        }}
        .stat-value {{
            font-size: 2rem;
            font-weight: 700;
            color: #e94560;
        }}
        .stat-label {{
            font-size: 12px;
            color: rgba(255,255,255,0.6);
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .tags {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }}
        .tag {{
            background: rgba(255,255,255,0.1);
            color: rgba(255,255,255,0.8);
            padding: 5px 12px;
            border-radius: 15px;
            font-size: 12px;
        }}
        .start-btn {{
            display: inline-block;
            background: linear-gradient(135deg, #e94560, #ff6b8a);
            color: #fff;
            padding: 15px 40px;
            border-radius: 30px;
            text-decoration: none;
            font-weight: 600;
            font-size: 16px;
            margin-top: 20px;
            transition: transform 0.2s, box-shadow 0.2s;
            box-shadow: 0 10px 30px rgba(233,69,96,0.4);
        }}
        .start-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 15px 40px rgba(233,69,96,0.5);
        }}

        /* Content Sections */
        .content {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 60px 40px;
        }}
        .section {{
            margin-bottom: 60px;
        }}
        .section-title {{
            font-family: 'Playfair Display', serif;
            font-size: 2rem;
            margin-bottom: 30px;
            padding-bottom: 15px;
            border-bottom: 2px solid rgba(255,255,255,0.1);
        }}

        /* Characters */
        .characters-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 25px;
        }}
        .character-card {{
            background: rgba(255,255,255,0.05);
            border-radius: 16px;
            overflow: hidden;
            border: 1px solid rgba(255,255,255,0.1);
            transition: transform 0.2s, box-shadow 0.2s;
            cursor: pointer;
        }}
        .character-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0,0,0,0.3);
        }}
        .character-card.main {{
            border-color: #e94560;
        }}
        .character-img {{
            width: 100%;
            height: 200px;
            object-fit: cover;
            background: rgba(0,0,0,0.3);
        }}
        .character-info {{
            padding: 20px;
        }}
        .character-name {{
            font-size: 1.2rem;
            font-weight: 600;
            margin-bottom: 5px;
        }}
        .character-role {{
            font-size: 12px;
            color: #e94560;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 10px;
        }}
        .character-desc {{
            font-size: 13px;
            color: rgba(255,255,255,0.7);
            line-height: 1.5;
            display: -webkit-box;
            -webkit-line-clamp: 3;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }}

        /* Modal/Popup Styles */
        .modal-overlay {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0,0,0,0.85);
            z-index: 1000;
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            display: flex;
            align-items: center;
            justify-content: center;
            opacity: 0;
            visibility: hidden;
            transition: opacity 0.3s ease, visibility 0.3s ease;
        }}
        .modal-overlay.active {{
            opacity: 1;
            visibility: visible;
        }}
        .modal-content {{
            background: linear-gradient(145deg, #1e1e30, #16213e);
            border-radius: 20px;
            max-width: 700px;
            width: 90%;
            max-height: 90vh;
            overflow-y: auto;
            position: relative;
            border: 1px solid rgba(255,255,255,0.1);
            box-shadow: 0 25px 80px rgba(0,0,0,0.5);
            transform: scale(0.9);
            transition: transform 0.3s ease;
        }}
        .modal-overlay.active .modal-content {{
            transform: scale(1);
        }}
        .modal-close {{
            position: absolute;
            top: 15px;
            right: 15px;
            width: 40px;
            height: 40px;
            background: rgba(255,255,255,0.1);
            border: none;
            border-radius: 50%;
            color: #fff;
            font-size: 24px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: background 0.2s, transform 0.2s;
            z-index: 10;
        }}
        .modal-close:hover {{
            background: #e94560;
            transform: rotate(90deg);
        }}
        .modal-image {{
            width: 100%;
            max-height: 400px;
            object-fit: contain;
            background: linear-gradient(135deg, #0f0c29, #24243e);
            border-radius: 20px 20px 0 0;
        }}
        .modal-body {{
            padding: 30px;
        }}
        .modal-header {{
            display: flex;
            align-items: center;
            gap: 15px;
            margin-bottom: 20px;
        }}
        .modal-title {{
            font-family: 'Playfair Display', serif;
            font-size: 2rem;
            font-weight: 700;
        }}
        .modal-badge {{
            background: #e94560;
            color: #fff;
            padding: 5px 12px;
            border-radius: 15px;
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .modal-meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 20px;
        }}
        .modal-meta-item {{
            background: rgba(255,255,255,0.08);
            padding: 8px 14px;
            border-radius: 8px;
            font-size: 13px;
        }}
        .modal-meta-item .label {{
            color: rgba(255,255,255,0.5);
            margin-right: 5px;
        }}
        .modal-meta-item .value {{
            color: #fff;
            font-weight: 500;
        }}
        .modal-section {{
            margin-bottom: 20px;
        }}
        .modal-section-title {{
            color: #e94560;
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            margin-bottom: 10px;
        }}
        .modal-text {{
            color: rgba(255,255,255,0.85);
            font-size: 15px;
            line-height: 1.7;
        }}
        .modal-visual-traits {{
            background: rgba(0,0,0,0.3);
            padding: 15px 20px;
            border-radius: 10px;
            font-family: 'Inter', sans-serif;
            font-size: 14px;
            color: rgba(255,255,255,0.9);
            line-height: 1.6;
            border-left: 3px solid #e94560;
        }}

        /* Chapters */
        .chapters-list {{
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}
        .chapter-card {{
            display: flex;
            align-items: center;
            background: rgba(255,255,255,0.05);
            border-radius: 12px;
            padding: 20px 25px;
            text-decoration: none;
            color: #fff;
            border: 1px solid rgba(255,255,255,0.1);
            transition: all 0.2s;
        }}
        .chapter-card:hover {{
            background: rgba(233,69,96,0.2);
            border-color: #e94560;
            transform: translateX(10px);
        }}
        .chapter-num {{
            font-size: 2rem;
            font-weight: 700;
            color: #e94560;
            min-width: 80px;
        }}
        .chapter-details {{
            flex: 1;
        }}
        .chapter-title {{
            font-size: 1.1rem;
            font-weight: 600;
            margin-bottom: 5px;
        }}
        .chapter-synopsis {{
            font-size: 13px;
            color: rgba(255,255,255,0.6);
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }}
        .chapter-panels {{
            font-size: 12px;
            color: rgba(255,255,255,0.5);
            min-width: 80px;
            text-align: right;
        }}

        /* Locations */
        .locations-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
            gap: 20px;
        }}
        .location-card {{
            position: relative;
            height: 200px;
            border-radius: 12px;
            overflow: hidden;
            cursor: pointer;
            border: 1px solid rgba(255,255,255,0.1);
            transition: border-color 0.2s, box-shadow 0.2s;
        }}
        .location-card:hover {{
            border-color: #e94560;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }}
        .location-card img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.3s;
        }}
        .location-card:hover img {{
            transform: scale(1.1);
        }}
        .location-overlay {{
            position: absolute;
            bottom: 0;
            left: 0;
            right: 0;
            padding: 20px;
            background: linear-gradient(transparent, rgba(0,0,0,0.9));
        }}
        .location-name {{
            font-size: 1.1rem;
            font-weight: 600;
        }}
        .location-click-hint {{
            font-size: 11px;
            color: rgba(255,255,255,0.5);
            margin-top: 5px;
            opacity: 0;
            transition: opacity 0.2s;
        }}
        .location-card:hover .location-click-hint {{
            opacity: 1;
        }}

        @media (max-width: 768px) {{
            .hero-content {{
                flex-direction: column;
                text-align: center;
                padding: 20px;
            }}
            .cover-image {{
                width: 200px;
                height: 300px;
            }}
            .hero-info h1 {{
                font-size: 2rem;
            }}
            .stats {{
                justify-content: center;
            }}
            .tags {{
                justify-content: center;
            }}
        }}
    </style>
</head>
<body>
    <a href="/" class="back-link">← All Webtoons</a>

    <div class="hero">
        <div class="hero-bg" style="background-image: url('{cover_img if cover_exists else (fallback_cover or '')}');"></div>
        <div class="hero-content">
            <img src="{cover_img if cover_exists else (fallback_cover or '')}" alt="{data['title']}" class="cover-image" onerror="this.style.background='linear-gradient(135deg, #e94560, #ff6b8a)'">
            <div class="hero-info">
                {'<span class="genre-tag">' + genre + '</span>' if genre else ''}
                <h1>{data['title']}</h1>
                <p class="premise">{data.get('description', data.get('premise', ''))}</p>
                <div class="stats">
                    <div class="stat">
                        <div class="stat-value">{len(chapters)}</div>
                        <div class="stat-label">Chapters</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">{total_segments}</div>
                        <div class="stat-label">Panels</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">{len(data.get('characters', []))}</div>
                        <div class="stat-label">Characters</div>
                    </div>
                </div>
                <div class="tags">
"""
        for tag in tags[:5]:
            html += f'                    <span class="tag">{tag}</span>\n'

        first_chapter_link = f"/view/{webtoon_id}/ch1" if chapters else "#"
        html += f"""
                </div>
                <a href="{first_chapter_link}" class="start-btn">Start Reading</a>
            </div>
        </div>
    </div>

    <div class="content">
        <div class="section">
            <h2 class="section-title">Characters</h2>
            <div class="characters-grid">
"""
        for char in main_chars + supporting_chars:
            char_id = char.get('id')
            char_img = f"/webtoons/{webtoon_id}/assets/characters/{char_id}.png"
            role = "Main Character" if char.get('main') else "Supporting"
            main_class = "main" if char.get('main') else ""
            # Use JSON encoding for safe data attributes
            char_data = json.dumps({
                'name': char.get('name', ''),
                'img': char_img,
                'role': role,
                'desc': char.get('description', ''),
                'visual': char.get('visual_traits', ''),
                'age': str(char.get('age', '')),
                'id': char_id
            })
            char_data_escaped = html_escape.escape(char_data)
            html += f"""
                <div class="character-card {main_class}" onclick='openCharacterModal({char_data_escaped})'>
                    <img src="{char_img}" alt="{html_escape.escape(char.get('name', ''))}" class="character-img" onerror="this.style.background='linear-gradient(135deg, #24243e, #302b63)'">
                    <div class="character-info">
                        <div class="character-role">{role}</div>
                        <div class="character-name">{html_escape.escape(char.get('name', ''))}</div>
                        <p class="character-desc">{html_escape.escape(char.get('description', ''))}</p>
                    </div>
                </div>
"""

        html += """
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">Chapters</h2>
            <div class="chapters-list">
"""
        for ch in chapters:
            html += f"""
                <a href="/view/{webtoon_id}/ch{ch['number']}" class="chapter-card">
                    <div class="chapter-num">{ch['number']}</div>
                    <div class="chapter-details">
                        <div class="chapter-title">{ch['title']}</div>
                        <div class="chapter-synopsis">{ch['synopsis']}</div>
                    </div>
                    <div class="chapter-panels">{ch['segments']} panels</div>
                </a>
"""

        html += """
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">Locations</h2>
            <div class="locations-grid">
"""
        for loc in data.get('locations', []):
            loc_id = loc.get('id')
            loc_img = f"/webtoons/{webtoon_id}/assets/locations/{loc_id}.jpg"
            # Use JSON encoding for safe data attributes
            loc_data = json.dumps({
                'name': loc.get('name', ''),
                'img': loc_img,
                'desc': loc.get('description', ''),
                'id': loc_id
            })
            loc_data_escaped = html_escape.escape(loc_data)
            html += f"""
                <div class="location-card" onclick='openLocationModal({loc_data_escaped})'>
                    <img src="{loc_img}" alt="{html_escape.escape(loc.get('name', ''))}" onerror="this.style.background='linear-gradient(135deg, #24243e, #302b63)'">
                    <div class="location-overlay">
                        <div class="location-name">{html_escape.escape(loc.get('name', ''))}</div>
                        <div class="location-click-hint">Click to view details</div>
                    </div>
                </div>
"""

        html += """
            </div>
        </div>
    </div>

    <!-- Modal for Character/Location popups -->
    <div id="modal-overlay" class="modal-overlay" onclick="closeModal(event)">
        <div class="modal-content" onclick="event.stopPropagation()">
            <button class="modal-close" onclick="closeModal()">&times;</button>
            <img id="modal-image" class="modal-image" src="" alt="">
            <div class="modal-body">
                <div class="modal-header">
                    <h2 id="modal-title" class="modal-title"></h2>
                    <span id="modal-badge" class="modal-badge"></span>
                </div>
                <div id="modal-meta" class="modal-meta"></div>
                <div id="modal-description" class="modal-section">
                    <div class="modal-section-title">Description</div>
                    <p class="modal-text"></p>
                </div>
                <div id="modal-visual-section" class="modal-section">
                    <div class="modal-section-title">Visual Traits</div>
                    <div class="modal-visual-traits"></div>
                </div>
            </div>
        </div>
    </div>

    <script>
        const modalOverlay = document.getElementById('modal-overlay');
        const modalImage = document.getElementById('modal-image');
        const modalTitle = document.getElementById('modal-title');
        const modalBadge = document.getElementById('modal-badge');
        const modalMeta = document.getElementById('modal-meta');
        const modalDescription = document.getElementById('modal-description');
        const modalVisualSection = document.getElementById('modal-visual-section');

        function openCharacterModal(data) {
            const { name, img, role, desc, visual, age, id } = data;

            modalImage.src = img;
            modalImage.alt = name;
            modalTitle.textContent = name;
            modalBadge.textContent = role;
            modalBadge.style.display = role ? 'inline-block' : 'none';

            // Build meta items
            let metaHtml = '';
            if (id) {
                metaHtml += `<div class="modal-meta-item"><span class="label">ID:</span><span class="value">${id}</span></div>`;
            }
            if (age && age !== 'None' && age !== '') {
                metaHtml += `<div class="modal-meta-item"><span class="label">Age:</span><span class="value">${age}</span></div>`;
            }
            modalMeta.innerHTML = metaHtml;
            modalMeta.style.display = metaHtml ? 'flex' : 'none';

            // Description
            if (desc) {
                modalDescription.querySelector('.modal-text').textContent = desc;
                modalDescription.style.display = 'block';
            } else {
                modalDescription.style.display = 'none';
            }

            // Visual traits
            if (visual) {
                modalVisualSection.querySelector('.modal-visual-traits').textContent = visual;
                modalVisualSection.style.display = 'block';
            } else {
                modalVisualSection.style.display = 'none';
            }

            showModal();
        }

        function openLocationModal(data) {
            const { name, img, desc, id } = data;

            modalImage.src = img;
            modalImage.alt = name;
            modalTitle.textContent = name;
            modalBadge.textContent = 'Location';
            modalBadge.style.display = 'inline-block';

            // Build meta items
            let metaHtml = '';
            if (id) {
                metaHtml += `<div class="modal-meta-item"><span class="label">ID:</span><span class="value">${id}</span></div>`;
            }
            modalMeta.innerHTML = metaHtml;
            modalMeta.style.display = metaHtml ? 'flex' : 'none';

            // Description
            if (desc) {
                modalDescription.querySelector('.modal-text').textContent = desc;
                modalDescription.style.display = 'block';
            } else {
                modalDescription.style.display = 'none';
            }

            // Hide visual traits for locations
            modalVisualSection.style.display = 'none';

            showModal();
        }

        function showModal() {
            document.body.style.overflow = 'hidden';
            modalOverlay.classList.add('active');
        }

        function closeModal(event) {
            if (event && event.target !== modalOverlay) return;
            modalOverlay.classList.remove('active');
            document.body.style.overflow = '';
        }

        // Close modal on Escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && modalOverlay.classList.contains('active')) {
                closeModal();
            }
        });
    </script>
</body>
</html>
"""
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(html.encode())

    def load_segment_generation_metadata(self, webtoon_dir, ch_num, segment_id):
        """Load generation metadata for a segment from metadata folder."""
        metadata_path = webtoon_dir / "assets" / "chapters" / f"ch{ch_num}" / "metadata" / f"{segment_id}.json"
        if metadata_path.exists():
            try:
                return json.loads(metadata_path.read_text())
            except:
                return None
        return None

    def load_character_metadata(self, webtoon_dir):
        """Load all character metadata from metadata folder."""
        char_meta = {}
        metadata_dir = webtoon_dir / "assets" / "characters" / "metadata"
        if metadata_dir.exists():
            for meta_file in metadata_dir.glob("*.json"):
                if meta_file.name != "characters_batch_metadata.json":
                    try:
                        data = json.loads(meta_file.read_text())
                        char_id = data.get("character_id", meta_file.stem)
                        char_meta[char_id] = data
                    except:
                        pass
        return char_meta

    def load_location_metadata(self, webtoon_dir):
        """Load all location metadata from metadata folder."""
        loc_meta = {}
        metadata_dir = webtoon_dir / "assets" / "locations" / "metadata"
        if metadata_dir.exists():
            for meta_file in metadata_dir.glob("*.json"):
                if meta_file.name != "locations_batch_metadata.json":
                    try:
                        data = json.loads(meta_file.read_text())
                        loc_id = data.get("location_id", meta_file.stem)
                        loc_meta[loc_id] = data
                    except:
                        pass
        return loc_meta

    def send_chapter_viewer(self, webtoon_id, chapter, debug_mode=False):
        """Send the chapter viewer page with vertical scroll."""
        webtoon_dir = WEBTOONS_DIR / webtoon_id
        webtoon_json = webtoon_dir / "webtoon.json"

        if not webtoon_json.exists():
            self.send_error(404, "Webtoon not found")
            return

        data = json.loads(webtoon_json.read_text())
        ch_num = int(chapter.replace("ch", ""))

        # Find chapter data
        chapter_data = None
        for ch in data.get("chapters", []):
            if ch["number"] == ch_num:
                chapter_data = ch
                break

        if not chapter_data:
            self.send_error(404, "Chapter not found")
            return

        # Get segment images
        ch_dir = webtoon_dir / "assets" / "chapters" / f"ch{ch_num}"
        segments = []

        if ch_dir.exists():
            # Get all jpg files sorted by name
            for img_file in sorted(ch_dir.glob("*.jpg")):
                if "raw" not in str(img_file):  # Skip raw folder
                    segments.append({
                        "id": img_file.stem,
                        "url": f"/webtoons/{webtoon_id}/assets/chapters/ch{ch_num}/{img_file.name}"
                    })

        # Build character ID to first name lookup
        char_names = {}
        for char in data.get("characters", []):
            char_id = char.get("id", "")
            full_name = char.get("name", char_id)
            # Get first name (first word before space or parenthesis)
            first_name = full_name.split()[0].split("(")[0] if full_name else char_id
            char_names[char_id] = first_name

        # Build segment metadata including scene info
        segment_meta = {}
        segment_scene_info = {}
        for scene in chapter_data.get("scenes", []):
            for seg in scene.get("segments", []):
                segment_meta[seg["id"]] = {
                    "narration": seg.get("narration"),
                    "dialogues": seg.get("dialogues", []),
                    "sfx": seg.get("sfx"),
                    # Full segment data for debug
                    "full": seg
                }
                segment_scene_info[seg["id"]] = {
                    "scene_id": scene.get("id"),
                    "scene_title": scene.get("title"),
                    "scene_sequence": scene.get("sequence"),
                    "location_id": scene.get("location_id"),
                    "time_of_day": scene.get("time_of_day"),
                    "scene_mood": scene.get("mood"),
                    "scene_summary": scene.get("summary")
                }

        # Load generation metadata if debug mode
        generation_meta = {}
        char_meta = {}
        loc_meta = {}
        if debug_mode:
            for seg in segments:
                gen_meta = self.load_segment_generation_metadata(webtoon_dir, ch_num, seg["id"])
                if gen_meta:
                    generation_meta[seg["id"]] = gen_meta
            char_meta = self.load_character_metadata(webtoon_dir)
            loc_meta = self.load_location_metadata(webtoon_dir)

        # Build debug toggle URL
        debug_toggle_url = f"/view/{webtoon_id}/ch{ch_num}{'?debug=1' if not debug_mode else ''}"
        debug_toggle_text = "Developer: OFF" if not debug_mode else "Developer: ON"

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>{data['title']} - Ch.{ch_num}: {chapter_data['title']}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Comic+Neue:wght@400;700&family=Bangers&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: #0a0a0f;
            min-height: 100vh;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }}
        .header {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            background: rgba(0,0,0,0.95);
            color: #fff;
            padding: 10px 15px;
            z-index: 100;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #222;
        }}
        .header a {{ color: #e94560; text-decoration: none; }}
        .header h1 {{ font-size: 16px; }}
        .debug-toggle {{
            background: {'#e94560' if debug_mode else '#333'};
            color: #fff !important;
            padding: 6px 12px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
            transition: background 0.2s;
            text-decoration: none;
        }}
        .debug-toggle:hover {{
            background: {'#ff6b8a' if debug_mode else '#555'};
            color: #fff !important;
        }}

        /* Debug panel for characters/locations at top */
        .debug-top-panel {{
            display: {'block' if debug_mode else 'none'};
            background: linear-gradient(180deg, #0d1117 0%, #161b22 100%);
            border-bottom: 2px solid #30363d;
            padding: 20px 24px;
            margin-top: 50px;
        }}
        .debug-section {{
            margin-bottom: 24px;
        }}
        .debug-section:last-child {{
            margin-bottom: 0;
        }}
        .debug-section-header {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
            margin-bottom: 16px;
            padding-bottom: 8px;
            border-bottom: 1px solid #30363d;
        }}
        .debug-section-header h3 {{
            color: #fff;
            font-size: 13px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            margin: 0;
        }}
        .debug-section-header .badge {{
            background: #238636;
            color: #fff;
            font-size: 10px;
            padding: 2px 8px;
            border-radius: 10px;
            font-weight: 500;
        }}
        .debug-section-header .icon {{
            font-size: 16px;
        }}
        .debug-cards {{
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 16px;
        }}
        .debug-card {{
            background: #21262d;
            border: 1px solid #30363d;
            border-radius: 12px;
            overflow: hidden;
            transition: transform 0.2s, box-shadow 0.2s;
            width: 280px;
            flex-shrink: 0;
            cursor: pointer;
        }}
        .debug-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 24px rgba(0,0,0,0.3);
            border-color: #58a6ff;
        }}

        /* Chapter viewer modal styles */
        .chapter-modal-overlay {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0,0,0,0.9);
            z-index: 1000;
            display: flex;
            align-items: center;
            justify-content: center;
            opacity: 0;
            visibility: hidden;
            transition: opacity 0.3s ease, visibility 0.3s ease;
        }}
        .chapter-modal-overlay.active {{
            opacity: 1;
            visibility: visible;
        }}
        .chapter-modal-content {{
            background: linear-gradient(145deg, #161b22, #0d1117);
            border-radius: 16px;
            max-width: 800px;
            width: 95%;
            max-height: 90vh;
            overflow-y: auto;
            position: relative;
            border: 1px solid #30363d;
            box-shadow: 0 25px 80px rgba(0,0,0,0.6);
            transform: scale(0.9);
            transition: transform 0.3s ease;
        }}
        .chapter-modal-overlay.active .chapter-modal-content {{
            transform: scale(1);
        }}
        .chapter-modal-close {{
            position: absolute;
            top: 15px;
            right: 15px;
            width: 36px;
            height: 36px;
            background: rgba(255,255,255,0.1);
            border: none;
            border-radius: 50%;
            color: #fff;
            font-size: 20px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: background 0.2s, transform 0.2s;
            z-index: 10;
        }}
        .chapter-modal-close:hover {{
            background: #f97583;
            transform: rotate(90deg);
        }}
        .chapter-modal-image {{
            width: 100%;
            max-height: 350px;
            object-fit: contain;
            background: #0d1117;
            border-radius: 16px 16px 0 0;
        }}
        .chapter-modal-body {{
            padding: 24px;
        }}
        .chapter-modal-header {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 16px;
        }}
        .chapter-modal-title {{
            font-size: 1.5rem;
            font-weight: 600;
            color: #fff;
        }}
        .chapter-modal-badge {{
            background: #238636;
            color: #fff;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
        }}
        .chapter-modal-badge.main {{
            background: #f97583;
        }}
        .chapter-modal-badge.location {{
            background: #58a6ff;
        }}
        .chapter-modal-meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 16px;
        }}
        .chapter-modal-meta-item {{
            background: #21262d;
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 12px;
            font-family: 'JetBrains Mono', monospace;
        }}
        .chapter-modal-meta-item .label {{
            color: #8b949e;
            margin-right: 4px;
        }}
        .chapter-modal-meta-item .value {{
            color: #79c0ff;
        }}
        .chapter-modal-section {{
            margin-bottom: 16px;
        }}
        .chapter-modal-section-title {{
            color: #f97583;
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 8px;
        }}
        .chapter-modal-text {{
            color: #c9d1d9;
            font-size: 14px;
            line-height: 1.6;
        }}
        .chapter-modal-prompt {{
            background: #0d1117;
            padding: 12px 16px;
            border-radius: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            color: #8b949e;
            line-height: 1.5;
            max-height: 200px;
            overflow-y: auto;
            border: 1px solid #21262d;
        }}
        .chapter-modal-visual {{
            background: #21262d;
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 13px;
            color: #c9d1d9;
            line-height: 1.5;
            border-left: 3px solid #f97583;
        }}
        .debug-card .card-image {{
            position: relative;
            width: 100%;
            height: 140px;
            overflow: hidden;
            background: #0d1117;
        }}
        .debug-card .card-image img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.3s;
        }}
        .debug-card:hover .card-image img {{
            transform: scale(1.05);
        }}
        .debug-card .card-image .overlay-badge {{
            position: absolute;
            top: 8px;
            right: 8px;
            background: rgba(0,0,0,0.7);
            color: #fff;
            font-size: 10px;
            padding: 3px 8px;
            border-radius: 4px;
            font-family: 'JetBrains Mono', monospace;
        }}
        .debug-card .card-image .main-badge {{
            position: absolute;
            top: 8px;
            left: 8px;
            background: #e94560;
            color: #fff;
            font-size: 9px;
            padding: 3px 8px;
            border-radius: 4px;
            font-weight: 600;
            text-transform: uppercase;
        }}
        .debug-card .card-body {{
            padding: 14px;
        }}
        .debug-card .card-title {{
            color: #fff;
            font-size: 14px;
            font-weight: 600;
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .debug-card .card-title .id-tag {{
            color: #8b949e;
            font-size: 11px;
            font-weight: 400;
            font-family: 'JetBrains Mono', monospace;
        }}
        .debug-card .card-meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 10px;
        }}
        .debug-card .meta-tag {{
            background: #30363d;
            color: #8b949e;
            font-size: 10px;
            padding: 4px 8px;
            border-radius: 4px;
            font-family: 'JetBrains Mono', monospace;
        }}
        .debug-card .meta-tag span {{
            color: #7ee787;
        }}
        .debug-card .card-description {{
            color: #8b949e;
            font-size: 11px;
            line-height: 1.5;
            margin-bottom: 10px;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }}
        .debug-card .prompt-preview {{
            font-size: 10px;
            color: #6e7681;
            background: #0d1117;
            padding: 10px;
            border-radius: 6px;
            max-height: 60px;
            overflow-y: auto;
            font-family: 'JetBrains Mono', monospace;
            line-height: 1.4;
            border: 1px solid #21262d;
        }}
        .debug-card .prompt-preview::-webkit-scrollbar {{
            width: 4px;
        }}
        .debug-card .prompt-preview::-webkit-scrollbar-track {{
            background: #0d1117;
        }}
        .debug-card .prompt-preview::-webkit-scrollbar-thumb {{
            background: #30363d;
            border-radius: 2px;
        }}

        .chapter-container {{
            max-width: {'1400px' if debug_mode else '800px'};
            margin: 0 auto;
            padding-top: {'10px' if debug_mode else '50px'};
        }}

        /* Segment row with debug panels */
        .segment-row {{
            display: {'flex' if debug_mode else 'block'};
            gap: 0;
            margin-bottom: {'2px' if debug_mode else '0'};
            background: {'#12121a' if debug_mode else 'transparent'};
        }}

        /* Left debug panel - Scene/Segment info */
        .debug-left {{
            display: {'block' if debug_mode else 'none'};
            width: 250px;
            flex-shrink: 0;
            background: #0d1117;
            border-right: 1px solid #333;
            padding: 10px;
            font-size: 11px;
            color: #888;
            font-family: 'JetBrains Mono', monospace;
        }}
        .debug-left .section-title {{
            color: #58a6ff;
            font-weight: 600;
            margin-bottom: 6px;
            text-transform: uppercase;
            font-size: 10px;
            letter-spacing: 0.5px;
        }}
        .debug-left .info-block {{
            margin-bottom: 12px;
            padding-bottom: 10px;
            border-bottom: 1px solid #222;
        }}
        .debug-left .info-row {{
            display: flex;
            margin-bottom: 3px;
        }}
        .debug-left .info-label {{
            color: #666;
            width: 70px;
            flex-shrink: 0;
        }}
        .debug-left .info-value {{
            color: #9cdcfe;
            word-break: break-word;
        }}
        .debug-left .info-value.type {{
            color: #dcdcaa;
        }}
        .debug-left .info-value.mood {{
            color: #ce9178;
        }}
        .debug-left .description {{
            color: #6a9955;
            font-size: 10px;
            line-height: 1.4;
            margin-top: 6px;
            max-height: 100px;
            overflow-y: auto;
        }}

        /* Center image area */
        .segment {{
            position: relative;
            flex: 1;
            min-width: 0;
        }}
        .segment img {{
            width: 100%;
            height: auto;
            display: block;
        }}
        .segment .text-overlay {{
            position: absolute;
            bottom: 10px;
            left: 10px;
            right: 10px;
            display: flex;
            flex-direction: column;
            gap: 8px;
            pointer-events: none;
        }}
        .segment .narration {{
            background: rgba(0, 0, 0, 0.75);
            color: #fff;
            padding: 12px 16px;
            border-radius: 4px;
            font-style: italic;
            font-size: 14px;
            line-height: 1.5;
            text-align: center;
            max-width: 90%;
            margin: 0 auto;
            box-shadow: 0 2px 8px rgba(0,0,0,0.3);
        }}
        .speech-bubble {{
            position: relative;
            background: #fff;
            color: #222;
            padding: 10px 14px;
            border-radius: 18px;
            max-width: 75%;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
            font-family: 'Comic Neue', cursive, sans-serif;
            font-size: 15px;
            line-height: 1.4;
        }}
        .speech-bubble::after {{
            content: '';
            position: absolute;
            bottom: -8px;
            left: 20px;
            border-width: 8px 6px 0 6px;
            border-style: solid;
            border-color: #fff transparent transparent transparent;
        }}
        .speech-bubble.right {{
            align-self: flex-end;
        }}
        .speech-bubble.right::after {{
            left: auto;
            right: 20px;
        }}
        .speech-bubble .speaker {{
            font-size: 11px;
            font-weight: 600;
            color: #888;
            margin-bottom: 2px;
            letter-spacing: 0.3px;
        }}
        .speech-bubble .text {{
            margin: 0;
        }}
        .segment .sfx {{
            font-family: 'Bangers', cursive, sans-serif;
            font-size: 32px;
            font-weight: 400;
            color: #fff;
            text-align: center;
            text-shadow:
                3px 3px 0 #e94560,
                -1px -1px 0 #e94560,
                1px -1px 0 #e94560,
                -1px 1px 0 #e94560,
                0 4px 8px rgba(0,0,0,0.5);
            letter-spacing: 3px;
            text-transform: uppercase;
        }}

        /* Right debug panel - Generation metadata */
        .debug-right {{
            display: {'block' if debug_mode else 'none'};
            width: 300px;
            flex-shrink: 0;
            background: #0d1117;
            border-left: 1px solid #333;
            padding: 10px;
            font-size: 10px;
            color: #888;
            font-family: 'JetBrains Mono', monospace;
            overflow-y: auto;
        }}
        .debug-right .section-title {{
            color: #f97583;
            font-weight: 600;
            margin-bottom: 6px;
            text-transform: uppercase;
            font-size: 10px;
            letter-spacing: 0.5px;
        }}
        .debug-right .meta-block {{
            margin-bottom: 10px;
            padding: 8px;
            background: #161b22;
            border-radius: 4px;
        }}
        .debug-right .meta-row {{
            display: flex;
            margin-bottom: 2px;
        }}
        .debug-right .meta-label {{
            color: #666;
            width: 80px;
            flex-shrink: 0;
        }}
        .debug-right .meta-value {{
            color: #79c0ff;
            word-break: break-word;
        }}
        .debug-right .prompt-text {{
            color: #8b949e;
            font-size: 9px;
            line-height: 1.4;
            margin-top: 6px;
            padding: 6px;
            background: #0a0a0f;
            border-radius: 3px;
            max-height: 150px;
            overflow-y: auto;
            white-space: pre-wrap;
        }}
        .debug-right .api-info {{
            margin-top: 8px;
            padding-top: 8px;
            border-top: 1px solid #222;
        }}
        .debug-right .token-info {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }}
        .debug-right .token-badge {{
            background: #238636;
            color: #fff;
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 9px;
        }}

        /* Developer mode editable fields */
        .description-edit, .creator-request {{
            width: 100%;
            background: #0a0a0f;
            border: 1px solid #30363d;
            border-radius: 4px;
            color: #c9d1d9;
            font-size: 11px;
            font-family: 'JetBrains Mono', monospace;
            padding: 8px;
            margin-top: 4px;
            resize: vertical;
            line-height: 1.4;
        }}
        .description-edit:focus, .creator-request:focus {{
            outline: none;
            border-color: #58a6ff;
            background: #0d1117;
        }}
        .creator-request {{
            font-style: italic;
            color: #8b949e;
        }}
        .creator-request:focus {{
            color: #c9d1d9;
        }}
        .regen-button {{
            width: 100%;
            background: linear-gradient(180deg, #238636 0%, #1a6b28 100%);
            color: #fff;
            border: 1px solid #2ea043;
            border-radius: 6px;
            padding: 10px 16px;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            margin-top: 12px;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
        }}
        .regen-button:hover {{
            background: linear-gradient(180deg, #2ea043 0%, #238636 100%);
            transform: translateY(-1px);
            box-shadow: 0 4px 8px rgba(35, 134, 54, 0.3);
        }}
        .regen-button:active {{
            transform: translateY(0);
        }}
        .regen-button:disabled {{
            background: #333;
            border-color: #444;
            cursor: not-allowed;
            opacity: 0.5;
        }}
        .regen-status {{
            margin-top: 8px;
            padding: 8px;
            border-radius: 4px;
            font-size: 11px;
            text-align: center;
        }}
        .regen-status.success {{
            background: #238636;
            color: #fff;
        }}
        .regen-status.error {{
            background: #da3633;
            color: #fff;
        }}
        .regen-status.loading {{
            background: #1f6feb;
            color: #fff;
        }}

        .end-card {{
            text-align: center;
            padding: 50px 20px;
            color: #fff;
        }}
        .end-card h2 {{ margin-bottom: 20px; }}
        .end-card a {{
            display: inline-block;
            background: #e94560;
            color: #fff;
            padding: 10px 20px;
            border-radius: 8px;
            text-decoration: none;
            margin: 5px;
        }}
        .loading {{
            text-align: center;
            padding: 50px;
            color: #666;
        }}
    </style>
</head>
<body>
    <div class="header">
        <a href="/">← Back</a>
        <h1>Ch.{ch_num}: {chapter_data['title']}</h1>
        <div style="display: flex; align-items: center; gap: 15px;">
            <span>{len(segments)} panels</span>
            <a href="{debug_toggle_url}" class="debug-toggle">{debug_toggle_text}</a>
        </div>
    </div>
"""
        # Debug top panel for characters and locations
        if debug_mode:
            char_count = len(data.get("characters", []))
            loc_count = len(data.get("locations", []))
            html += f"""
    <div class="debug-top-panel">
        <div class="debug-section">
            <div class="debug-section-header">
                <span class="icon">👤</span>
                <h3>Characters</h3>
                <span class="badge">{char_count}</span>
            </div>
            <div class="debug-cards">
"""
            for char in data.get("characters", []):
                char_id = char.get("id")
                char_gen = char_meta.get(char_id, {})
                char_img = f"/webtoons/{webtoon_id}/assets/characters/{char_id}.png"
                char_prompt_short = html_escape.escape(char_gen.get("prompt", "No generation data")[:200])
                char_desc_short = html_escape.escape(char.get("description", "")[:100])
                is_main = char.get('main', False)
                main_badge = '<span class="main-badge">Main</span>' if is_main else ''
                age = char.get('age', 'N/A')

                # Full data for modal
                char_modal_data = json.dumps({
                    'name': char.get('name', ''),
                    'img': char_img,
                    'id': char_id,
                    'isMain': is_main,
                    'age': str(age),
                    'desc': char.get('description', ''),
                    'visual': char.get('visual_traits', ''),
                    'prompt': char_gen.get('prompt', 'No generation data')
                })
                char_modal_escaped = html_escape.escape(char_modal_data)

                html += f"""
                <div class="debug-card" onclick='openChapterCharModal({char_modal_escaped})'>
                    <div class="card-image">
                        <img src="{char_img}" alt="{html_escape.escape(char.get('name', ''))}" onerror="this.parentElement.style.display='none'">
                        {main_badge}
                        <span class="overlay-badge">{age}</span>
                    </div>
                    <div class="card-body">
                        <div class="card-title">
                            {html_escape.escape(char.get('name', ''))}
                            <span class="id-tag">{char_id}</span>
                        </div>
                        <div class="card-description">{char_desc_short}</div>
                        <div class="prompt-preview">{char_prompt_short}...</div>
                    </div>
                </div>
"""
            html += f"""
            </div>
        </div>
        <div class="debug-section">
            <div class="debug-section-header">
                <span class="icon">📍</span>
                <h3>Locations</h3>
                <span class="badge">{loc_count}</span>
            </div>
            <div class="debug-cards">
"""
            for loc in data.get("locations", []):
                loc_id = loc.get("id")
                loc_gen = loc_meta.get(loc_id, {})
                loc_img = f"/webtoons/{webtoon_id}/assets/locations/{loc_id}.jpg"
                loc_prompt_short = html_escape.escape(loc_gen.get("prompt", "No generation data")[:200])
                loc_desc_short = html_escape.escape(loc.get("description", "")[:100])

                # Full data for modal
                loc_modal_data = json.dumps({
                    'name': loc.get('name', ''),
                    'img': loc_img,
                    'id': loc_id,
                    'desc': loc.get('description', ''),
                    'prompt': loc_gen.get('prompt', 'No generation data')
                })
                loc_modal_escaped = html_escape.escape(loc_modal_data)

                html += f"""
                <div class="debug-card" onclick='openChapterLocModal({loc_modal_escaped})'>
                    <div class="card-image">
                        <img src="{loc_img}" alt="{html_escape.escape(loc.get('name', ''))}" onerror="this.parentElement.style.display='none'">
                        <span class="overlay-badge">{loc_id}</span>
                    </div>
                    <div class="card-body">
                        <div class="card-title">{html_escape.escape(loc.get('name', ''))}</div>
                        <div class="card-description">{loc_desc_short}</div>
                        <div class="prompt-preview">{loc_prompt_short}...</div>
                    </div>
                </div>
"""
            html += """
            </div>
        </div>
    </div>
"""

        html += """
    <div class="chapter-container">
"""
        if not segments:
            html += """
        <div class="loading">
            <p>Generating segments...</p>
            <p>This page will auto-refresh.</p>
        </div>
"""
        else:
            for seg in segments:
                meta = segment_meta.get(seg["id"], {})
                scene_info = segment_scene_info.get(seg["id"], {})
                gen_meta = generation_meta.get(seg["id"], {})
                full_seg = meta.get("full", {})

                html += f"""
        <div class="segment-row">
"""
                # Left debug panel - Scene/Segment info
                if debug_mode:
                    seg_type = full_seg.get('segment_type', 'N/A')
                    seg_mood = full_seg.get('mood', 'N/A')
                    shot_type = full_seg.get('shot_type', 'N/A')
                    height_hint = full_seg.get('height_hint', 'N/A')
                    seg_chars = ', '.join(full_seg.get('characters', [])) or 'None'
                    seg_desc = html_escape.escape(full_seg.get('description', '')[:500])

                    html += f"""
            <div class="debug-left">
                <div class="info-block">
                    <div class="section-title">Scene</div>
                    <div class="info-row"><span class="info-label">id:</span><span class="info-value">{scene_info.get('scene_id', 'N/A')}</span></div>
                    <div class="info-row"><span class="info-label">title:</span><span class="info-value">{scene_info.get('scene_title', 'N/A')}</span></div>
                    <div class="info-row"><span class="info-label">seq:</span><span class="info-value">{scene_info.get('scene_sequence', 'N/A')}</span></div>
                    <div class="info-row"><span class="info-label">location:</span><span class="info-value">{scene_info.get('location_id', 'N/A')}</span></div>
                    <div class="info-row"><span class="info-label">time:</span><span class="info-value">{scene_info.get('time_of_day', 'N/A')}</span></div>
                    <div class="info-row"><span class="info-label">mood:</span><span class="info-value mood">{scene_info.get('scene_mood', 'N/A')}</span></div>
                </div>
                <div class="info-block">
                    <div class="section-title">Segment</div>
                    <div class="info-row"><span class="info-label">id:</span><span class="info-value">{seg['id']}</span></div>
                    <div class="info-row"><span class="info-label">seq:</span><span class="info-value">{full_seg.get('sequence', 'N/A')}</span></div>
                    <div class="info-row"><span class="info-label">type:</span><span class="info-value type">{seg_type}</span></div>
                    <div class="info-row"><span class="info-label">shot:</span><span class="info-value">{shot_type}</span></div>
                    <div class="info-row"><span class="info-label">mood:</span><span class="info-value mood">{seg_mood}</span></div>
                    <div class="info-row"><span class="info-label">height:</span><span class="info-value">{height_hint}</span></div>
                    <div class="info-row"><span class="info-label">chars:</span><span class="info-value">{seg_chars}</span></div>
                </div>
                <div class="section-title">Description</div>
                <div class="description">{seg_desc}</div>
            </div>
"""

                # Center - Image
                html += f"""
            <div class="segment" id="{seg['id']}">
                <img src="{seg['url']}" alt="{seg['id']}" loading="lazy">
"""
                # Add overlays for narration/dialogue/sfx
                if meta.get("narration") or meta.get("dialogues") or meta.get("sfx"):
                    html += """                <div class="text-overlay">
"""
                    if meta.get("narration"):
                        html += f"""                    <div class="narration">{meta['narration']}</div>
"""
                    if meta.get("sfx"):
                        html += f"""                    <div class="sfx">{meta['sfx']}</div>
"""
                    dialogues = meta.get("dialogues", [])
                    for i, dlg in enumerate(dialogues):
                        # Alternate left/right for visual variety
                        side_class = "right" if i % 2 == 1 else ""
                        char_id = dlg.get('character_id', '')
                        speaker = char_names.get(char_id, char_id)
                        text = dlg.get('text', '')
                        html += f"""                    <div class="speech-bubble {side_class}">
                        <div class="speaker">{speaker}</div>
                        <p class="text">{text}</p>
                    </div>
"""
                    html += """                </div>
"""
                html += """            </div>
"""

                # Right debug panel - Generation metadata
                if debug_mode:
                    gen_input = gen_meta.get("input_params", {})
                    dimensions = gen_meta.get("dimensions", {})
                    usage = gen_meta.get("usage", {})
                    prompt_text = html_escape.escape(gen_meta.get("prompt", "No prompt data")[:800])

                    html += f"""
            <div class="debug-right">
                <div class="section-title">Generation Metadata</div>
                <div class="meta-block">
                    <div class="meta-row"><span class="meta-label">model:</span><span class="meta-value">{gen_input.get('model', 'N/A')}</span></div>
                    <div class="meta-row"><span class="meta-label">art_style:</span><span class="meta-value">{gen_input.get('art_style', 'N/A')}</span></div>
                    <div class="meta-row"><span class="meta-label">palette:</span><span class="meta-value">{gen_input.get('color_palette', 'N/A')}</span></div>
                    <div class="meta-row"><span class="meta-label">shot:</span><span class="meta-value">{gen_input.get('shot_type', 'N/A')}</span></div>
                    <div class="meta-row"><span class="meta-label">mood:</span><span class="meta-value">{gen_input.get('mood', 'N/A')}</span></div>
                    <div class="meta-row"><span class="meta-label">height:</span><span class="meta-value">{gen_input.get('height_hint', 'N/A')}</span></div>
                </div>
                <div class="meta-block">
                    <div class="meta-row"><span class="meta-label">output:</span><span class="meta-value">{gen_meta.get('output_path', 'N/A')}</span></div>
                    <div class="meta-row"><span class="meta-label">dims:</span><span class="meta-value">{dimensions.get('width', '?')}x{dimensions.get('height', '?')}</span></div>
                </div>
                <div class="section-title" style="margin-top: 8px;">Description (editable)</div>
                <textarea class="description-edit" id="desc_{seg['id']}" rows="3">{html_escape.escape(full_seg.get('description', ''))}</textarea>

                <div class="section-title" style="margin-top: 8px;">Creator Request</div>
                <textarea class="creator-request" id="request_{seg['id']}" rows="2" placeholder="e.g., 'Make Teddy's bow more red' or 'Add more flowers in background'"></textarea>

                <button class="regen-button" onclick="regenerateSegment('{webtoon_id}', {ch_num}, '{seg['id']}')">🔄 Regenerate Panel</button>
                <div class="regen-status" id="status_{seg['id']}" style="display: none;"></div>

                <div class="section-title" style="margin-top: 12px;">Panel #{full_seg.get('sequence', '?')}</div>
                <div class="section-title" style="margin-top: 8px;">Original Generation Prompt</div>
                <div class="prompt-text">{prompt_text}</div>
                <div class="api-info">
                    <div class="section-title">API Response</div>
                    <div class="meta-row"><span class="meta-label">model:</span><span class="meta-value">{gen_meta.get('model_used', 'N/A')}</span></div>
                    <div class="token-info">
                        <span class="token-badge">in: {usage.get('prompt_tokens', 0)}</span>
                        <span class="token-badge">out: {usage.get('completion_tokens', 0)}</span>
                        <span class="token-badge">total: {usage.get('total_tokens', 0)}</span>
                    </div>
                </div>
            </div>
"""
                html += """
        </div>
"""

        html += f"""
        <div class="end-card">
            <h2>End of Chapter {ch_num}</h2>
            <a href="/">Back to Index</a>
        </div>
    </div>

    <!-- Modal for Character/Location popups in chapter viewer -->
    <div id="chapter-modal-overlay" class="chapter-modal-overlay" onclick="closeChapterModal(event)">
        <div class="chapter-modal-content" onclick="event.stopPropagation()">
            <button class="chapter-modal-close" onclick="closeChapterModal()">&times;</button>
            <img id="chapter-modal-image" class="chapter-modal-image" src="" alt="">
            <div class="chapter-modal-body">
                <div class="chapter-modal-header">
                    <h2 id="chapter-modal-title" class="chapter-modal-title"></h2>
                    <span id="chapter-modal-badge" class="chapter-modal-badge"></span>
                </div>
                <div id="chapter-modal-meta" class="chapter-modal-meta"></div>
                <div id="chapter-modal-desc" class="chapter-modal-section">
                    <div class="chapter-modal-section-title">Description</div>
                    <p class="chapter-modal-text"></p>
                </div>
                <div id="chapter-modal-visual" class="chapter-modal-section">
                    <div class="chapter-modal-section-title">Visual Traits</div>
                    <div class="chapter-modal-visual"></div>
                </div>
                <div id="chapter-modal-prompt-section" class="chapter-modal-section">
                    <div class="chapter-modal-section-title">Generation Prompt</div>
                    <div class="chapter-modal-prompt"></div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Auto-refresh only if segments are still being generated and not in developer mode
        const debugMode = {'true' if debug_mode else 'false'};
        const segmentCount = {len(segments)};
        const segmentsWithImages = {sum(1 for seg in segments if seg.get('url'))};
        const isGenerating = segmentCount > 0 && segmentsWithImages < segmentCount;

        // Only auto-refresh if:
        // 1. We're NOT in developer mode
        // 2. Segments are still being generated
        if (!debugMode && isGenerating) {{
            console.log(`Auto-refresh enabled: ${{segmentsWithImages}}/${{segmentCount}} segments generated`);
            setTimeout(() => location.reload(), 10000); // Refresh every 10 seconds
        }} else if (debugMode) {{
            console.log('Developer mode: Auto-refresh disabled');
        }} else {{
            console.log('All segments generated: Auto-refresh disabled');
        }}

        // Chapter modal functions
        const chapterModalOverlay = document.getElementById('chapter-modal-overlay');
        const chapterModalImage = document.getElementById('chapter-modal-image');
        const chapterModalTitle = document.getElementById('chapter-modal-title');
        const chapterModalBadge = document.getElementById('chapter-modal-badge');
        const chapterModalMeta = document.getElementById('chapter-modal-meta');
        const chapterModalDesc = document.getElementById('chapter-modal-desc');
        const chapterModalVisual = document.getElementById('chapter-modal-visual');
        const chapterModalPromptSection = document.getElementById('chapter-modal-prompt-section');

        function openChapterCharModal(data) {{
            const {{ name, img, id, isMain, age, desc, visual, prompt }} = data;

            chapterModalImage.src = img;
            chapterModalImage.alt = name;
            chapterModalTitle.textContent = name;
            chapterModalBadge.textContent = isMain ? 'Main Character' : 'Supporting';
            chapterModalBadge.className = 'chapter-modal-badge' + (isMain ? ' main' : '');

            // Build meta items
            let metaHtml = '';
            if (id) {{
                metaHtml += `<div class="chapter-modal-meta-item"><span class="label">ID:</span><span class="value">${{id}}</span></div>`;
            }}
            if (age && age !== 'None' && age !== 'N/A' && age !== '') {{
                metaHtml += `<div class="chapter-modal-meta-item"><span class="label">Age:</span><span class="value">${{age}}</span></div>`;
            }}
            chapterModalMeta.innerHTML = metaHtml;
            chapterModalMeta.style.display = metaHtml ? 'flex' : 'none';

            // Description
            if (desc) {{
                chapterModalDesc.querySelector('.chapter-modal-text').textContent = desc;
                chapterModalDesc.style.display = 'block';
            }} else {{
                chapterModalDesc.style.display = 'none';
            }}

            // Visual traits
            if (visual) {{
                chapterModalVisual.querySelector('.chapter-modal-visual').textContent = visual;
                chapterModalVisual.style.display = 'block';
            }} else {{
                chapterModalVisual.style.display = 'none';
            }}

            // Generation prompt
            if (prompt && prompt !== 'No generation data') {{
                chapterModalPromptSection.querySelector('.chapter-modal-prompt').textContent = prompt;
                chapterModalPromptSection.style.display = 'block';
            }} else {{
                chapterModalPromptSection.style.display = 'none';
            }}

            showChapterModal();
        }}

        function openChapterLocModal(data) {{
            const {{ name, img, id, desc, prompt }} = data;

            chapterModalImage.src = img;
            chapterModalImage.alt = name;
            chapterModalTitle.textContent = name;
            chapterModalBadge.textContent = 'Location';
            chapterModalBadge.className = 'chapter-modal-badge location';

            // Build meta items
            let metaHtml = '';
            if (id) {{
                metaHtml += `<div class="chapter-modal-meta-item"><span class="label">ID:</span><span class="value">${{id}}</span></div>`;
            }}
            chapterModalMeta.innerHTML = metaHtml;
            chapterModalMeta.style.display = metaHtml ? 'flex' : 'none';

            // Description
            if (desc) {{
                chapterModalDesc.querySelector('.chapter-modal-text').textContent = desc;
                chapterModalDesc.style.display = 'block';
            }} else {{
                chapterModalDesc.style.display = 'none';
            }}

            // Hide visual traits for locations
            chapterModalVisual.style.display = 'none';

            // Generation prompt
            if (prompt && prompt !== 'No generation data') {{
                chapterModalPromptSection.querySelector('.chapter-modal-prompt').textContent = prompt;
                chapterModalPromptSection.style.display = 'block';
            }} else {{
                chapterModalPromptSection.style.display = 'none';
            }}

            showChapterModal();
        }}

        function showChapterModal() {{
            document.body.style.overflow = 'hidden';
            chapterModalOverlay.classList.add('active');
        }}

        function closeChapterModal(event) {{
            if (event && event.target !== chapterModalOverlay) return;
            chapterModalOverlay.classList.remove('active');
            document.body.style.overflow = '';
        }}

        // Close modal on Escape key
        document.addEventListener('keydown', (e) => {{
            if (e.key === 'Escape' && chapterModalOverlay.classList.contains('active')) {{
                closeChapterModal();
            }}
        }});

        // Track ongoing regenerations for parallel processing
        const activeRegenerations = new Set();

        // Regenerate segment function (supports parallel execution)
        async function regenerateSegment(webtoonId, chapterNum, segmentId) {{
            const descElem = document.getElementById('desc_' + segmentId);
            const requestElem = document.getElementById('request_' + segmentId);
            const statusElem = document.getElementById('status_' + segmentId);
            const buttonElem = event.target;

            // Check if this segment is already being regenerated
            if (activeRegenerations.has(segmentId)) {{
                statusElem.style.display = 'block';
                statusElem.className = 'regen-status loading';
                statusElem.textContent = '⏳ Already regenerating...';
                return;
            }}

            const newDescription = descElem.value;
            const creatorRequest = requestElem.value;

            // Mark as regenerating
            activeRegenerations.add(segmentId);

            // Show loading status
            statusElem.style.display = 'block';
            statusElem.className = 'regen-status loading';
            statusElem.textContent = '⏳ Regenerating panel...';
            buttonElem.disabled = true;

            try {{
                const response = await fetch('/api/regenerate', {{
                    method: 'POST',
                    headers: {{
                        'Content-Type': 'application/json',
                    }},
                    body: JSON.stringify({{
                        webtoon_id: webtoonId,
                        chapter_number: chapterNum,
                        segment_id: segmentId,
                        new_description: newDescription,
                        creator_request: creatorRequest
                    }})
                }});

                const result = await response.json();

                if (result.success) {{
                    statusElem.className = 'regen-status success';
                    statusElem.textContent = '✓ Panel regenerated! Loading new image...';

                    // Find the image element for this segment
                    const segmentDiv = document.getElementById(segmentId);
                    const imageElem = segmentDiv ? segmentDiv.querySelector('img') : null;

                    console.log('Segment ID:', segmentId);
                    console.log('Segment div:', segmentDiv);
                    console.log('Image element:', imageElem);

                    if (imageElem) {{
                        const originalSrc = imageElem.src.split('?')[0]; // Remove old cache buster
                        const newSrc = originalSrc + '?t=' + new Date().getTime();

                        console.log('Original src:', originalSrc);
                        console.log('New src:', newSrc);

                        // Set a timeout in case image doesn't load
                        const loadTimeout = setTimeout(() => {{
                            console.log('Image load timeout - reloading page');
                            statusElem.textContent = '✓ Reloading page to show new image...';
                            setTimeout(() => location.reload(), 500);
                        }}, 5000); // 5 second timeout

                        // Wait for image to load
                        imageElem.onload = function() {{
                            clearTimeout(loadTimeout);
                            console.log('Image loaded successfully');
                            statusElem.textContent = '✓ Panel updated successfully!';
                            setTimeout(() => {{
                                statusElem.style.display = 'none';
                                buttonElem.disabled = false;
                                activeRegenerations.delete(segmentId);
                            }}, 2000);
                        }};

                        imageElem.onerror = function() {{
                            clearTimeout(loadTimeout);
                            console.error('Image load error');
                            statusElem.className = 'regen-status error';
                            statusElem.textContent = '✗ Error loading new image - reloading page...';
                            setTimeout(() => location.reload(), 1000);
                        }};

                        // Trigger reload by changing src
                        imageElem.src = newSrc;
                    }} else {{
                        console.log('Image element not found - reloading page');
                        statusElem.textContent = '✓ Reloading page to show new image...';
                        setTimeout(() => location.reload(), 1000);
                    }}
                }} else {{
                    statusElem.className = 'regen-status error';
                    statusElem.textContent = '✗ Error: ' + (result.error || 'Unknown error');
                    buttonElem.disabled = false;
                    activeRegenerations.delete(segmentId);
                }}
            }} catch (error) {{
                statusElem.className = 'regen-status error';
                statusElem.textContent = '✗ Network error: ' + error.message;
                buttonElem.disabled = false;
                activeRegenerations.delete(segmentId);
            }}
        }}
    </script>
</body>
</html>
"""
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(html.encode())

    def send_webtoons_list(self):
        """Send JSON list of webtoons."""
        webtoons = []
        for webtoon_dir in WEBTOONS_DIR.iterdir():
            if webtoon_dir.is_dir():
                webtoon_json = webtoon_dir / "webtoon.json"
                if webtoon_json.exists():
                    data = json.loads(webtoon_json.read_text())
                    webtoons.append({
                        "id": data["id"],
                        "title": data["title"],
                        "chapters": len(data.get("chapters", []))
                    })

        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(webtoons).encode())

    def send_webtoon_data(self, webtoon_id):
        """Send JSON data for a specific webtoon."""
        webtoon_json = WEBTOONS_DIR / webtoon_id / "webtoon.json"
        if webtoon_json.exists():
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(webtoon_json.read_bytes())
        else:
            self.send_error(404, "Webtoon not found")

    def do_POST(self):
        """Handle POST requests for regeneration."""
        import subprocess

        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/api/regenerate":
            # Read the request body
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))

            webtoon_id = data.get('webtoon_id')
            chapter_number = data.get('chapter_number')
            segment_id = data.get('segment_id')
            new_description = data.get('new_description', '')
            creator_request = data.get('creator_request', '')

            try:
                # Load webtoon.json
                webtoon_json_path = WEBTOONS_DIR / webtoon_id / "webtoon.json"
                with open(webtoon_json_path, 'r') as f:
                    webtoon_data = json.load(f)

                # Update the segment description if changed
                for chapter in webtoon_data['chapters']:
                    if chapter['number'] == chapter_number:
                        for scene in chapter['scenes']:
                            for segment in scene['segments']:
                                if segment['id'] == segment_id:
                                    # Update description
                                    if new_description:
                                        segment['description'] = new_description

                                    # Append creator request to description if provided
                                    if creator_request:
                                        segment['description'] += f" Creator note: {creator_request}"
                                    break

                # Save updated webtoon.json
                with open(webtoon_json_path, 'w') as f:
                    json.dump(webtoon_data, f, indent=2)

                # Call regenerate_segment.py script
                venv_python = Path.cwd() / "venv" / "bin" / "python"
                script_path = Path.cwd() / "skills" / "image-generator" / "regenerate_segment.py"

                result = subprocess.run(
                    [str(venv_python), str(script_path), str(webtoon_json_path), segment_id, "hard"],
                    capture_output=True,
                    text=True,
                    timeout=120
                )

                if result.returncode == 0:
                    response = {"success": True, "message": "Segment regenerated successfully"}
                else:
                    response = {"success": False, "error": f"Regeneration failed: {result.stderr}"}

            except Exception as e:
                response = {"success": False, "error": str(e)}

            # Send response
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_error(404, "Endpoint not found")


def run_server():
    """Run the web server."""
    os.chdir(Path(__file__).parent)

    with socketserver.TCPServer(("", PORT), WebtoonHandler) as httpd:
        print(f"Webtoon Viewer running at http://localhost:{PORT}")
        print(f"Press Ctrl+C to stop")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    run_server()
