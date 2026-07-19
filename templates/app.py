from flask import Flask, render_html, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import re

app = Flask(__name__)

def extract_backbone(soup):
    """
    Strips away text content, scripts, and media to reveal 
    the raw structural HTML layout (the 'backbone').
    """
    # Remove script and style elements
    for script in soup(["script", "style", "svg", "noscript", "iframe", "img"]):
        script.decompose()
    
    # Strip text content from elements but preserve structural nodes
    for element in soup.find_all(True):
        element.string = ""
        # Keep classes and ids for structural review, remove other verbose attributes
        attrs_to_keep = {}
        if 'class' in element.attrs:
            attrs_to_keep['class'] = element.attrs['class']
        if 'id' in element.attrs:
            attrs_to_keep['id'] = element.attrs['id']
        element.attrs = attrs_to_keep

    return soup.prettify()

def extract_ui_assets(soup, base_url):
    """
    Extracts stylesheets, inline styles, background images, and color suggestions.
    """
    styles = []
    backgrounds = []
    
    # 1. Gather external stylesheets
    for link in soup.find_all('link', rel='stylesheet'):
        href = link.get('href')
        if href:
            full_url = urljoin(base_url, href)
            styles.append(full_url)
            
    # 2. Extract inline styles and background images/colors
    for tag in soup.find_all(True, style=True):
        style_attr = tag['style']
        
        # Look for background colors or images
        bg_match = re.search(r'background(?:-image|-color)?\s*:\s*([^;]+)', style_attr, re.IGNORECASE)
        if bg_match:
            val = bg_match.group(1).strip()
            # If it's a URL, make it absolute
            url_match = re.search(r'url\(([\'"]?)(.*?)\1\)', val)
            if url_match:
                bg_img_url = urljoin(base_url, url_match.group(2))
                backgrounds.append({"type": "image", "value": bg_img_url})
            else:
                backgrounds.append({"type": "color/value", "value": val})

    return {
        "stylesheets": styles,
        "backgrounds": backgrounds[:15]  # Limit output size
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    target_url = request.form.get('url')
    if not target_url:
        return jsonify({"error": "Please provide a valid URL"}), 400
    
    if not target_url.startswith(('http://', 'https://')):
        target_url = 'https://' + target_url

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(target_url, headers=headers, timeout=10)
        response.raise_for_status()
    except Exception as e:
        return jsonify({"error": f"Failed to retrieve URL: {str(e)}"}), 500

    # Parse primary structures
    soup = BeautifulSoup(response.text, 'html.parser')
    ui_assets = extract_ui_assets(soup, target_url)
    
    # Extract structural skeleton
    backbone_soup = BeautifulSoup(response.text, 'html.parser')
    backbone_html = extract_backbone(backbone_soup)

    return jsonify({
        "url": target_url,
        "title": soup.title.string if soup.title else "No Title Found",
        "stylesheets": ui_assets["stylesheets"],
        "backgrounds": ui_assets["backgrounds"],
        "backbone": backbone_html
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)
