# Import torch first on Windows to avoid DLL conflicts
try:
    import torch
except ImportError:
    pass

from flask import Flask, render_template, send_from_directory, request, jsonify

import json
import os
import sys
from pathlib import Path

# Ensure the src directory is importable when running from the project root
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    from flask_cors import CORS
except ImportError:
    class CORS:
        def __init__(self, app=None, *args, **kwargs):
            self.app = app

        def __call__(self, *args, **kwargs):
            return args[0] if args else self.app

from api import FAQChatbotAPI
from faq_matcher import FAQMatcher

import importlib
importlib.reload(sys.modules['faq_matcher'])
importlib.reload(sys.modules['api'])

# Create Flask app
app = Flask(__name__)
CORS(app)

# Initialize API and global matchers
api = FAQChatbotAPI(faqs_path='../data/faqs.json', threshold=0.3)
api.create_session()
suggest_matcher = FAQMatcher(faqs_path='../data/faqs.json', threshold=0.2)

# Get the directory where this file is located
BASE_DIR = Path(__file__).parent

# ============ STATIC FILE ROUTES ============
@app.route('/')
def index():
    """Serve main HTML file"""
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/<path:filename>')
def serve_static(filename):
    """Serve static files (CSS, JS, etc.)"""
    return send_from_directory(BASE_DIR, filename)

# ============ API ROUTES ============

@app.route('/api/ask', methods=['POST'])
def ask_question():
    """
    Answer a question
    POST body: {"question": "user question"}
    """
    try:
        data = request.get_json()
        question = data.get('question', '').strip()

        if not question:
            return jsonify({
                'success': False,
                'error': 'Question cannot be empty'
            }), 400

        # Get response from matcher
        result = api.matcher.find_best_match(question)

        return jsonify({
            'success': result['success'],
            'question': question,
            'answer': result.get('answer'),
            'faq_id': result.get('faq_id'),
            'similarity_score': result.get('similarity_score', 0),
            'message': result.get('message')
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/suggest', methods=['POST'])
def suggest():
    """
    Get FAQ suggestions for a question
    POST body: {"question": "user question", "top_k": 3}
    """
    try:
        data = request.get_json()
        question = data.get('question', '').strip()
        top_k = data.get('top_k', 3)

        if not question:
            return jsonify({'success': False, 'error': 'Question cannot be empty'}), 400

        suggestions = suggest_matcher.find_top_matches(question, top_k)

        return jsonify({
            'success': True,
            'question': question,
            'suggestions': suggestions,
            'count': len(suggestions)
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/search', methods=['GET'])
def search():
    """
    Search FAQs by keyword
    Query params: keyword=search_term
    """
    try:
        keyword = request.args.get('keyword', '').strip()

        if not keyword:
            return jsonify({'success': False, 'error': 'Keyword cannot be empty'}), 400

        result = api.search_faq(keyword)
        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/faq/<int:faq_id>', methods=['GET'])
def get_faq(faq_id):
    """Get FAQ by ID"""
    try:
        result = api.get_faq_by_id(faq_id)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/faqs', methods=['GET'])
def list_faqs():
    """
    List all FAQs with pagination
    Query params: skip=0, limit=10
    """
    try:
        skip = request.args.get('skip', 0, type=int)
        limit = request.args.get('limit', None, type=int)
        
        result = api.list_all_faqs(skip, limit)
        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def stats():
    """Get chatbot statistics"""
    try:
        result = api.get_stats()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/threshold', methods=['POST'])
def set_threshold():
    """
    Update similarity threshold
    POST body: {"threshold": 0.5}
    """
    try:
        data = request.get_json()
        new_threshold = data.get('threshold', 0.3)
        
        result = api.update_threshold(new_threshold)
        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/reload', methods=['POST'])
def reload_faqs():
    """Reload FAQs from JSON file and rebuild embeddings/vectors"""
    try:
        api.matcher.reload_faqs()
        suggest_matcher.reload_faqs()
        return jsonify({
            'success': True,
            'message': f"Reloaded FAQ database successfully. Total FAQs: {len(api.matcher.get_all_faqs())}"
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ============ ERROR HANDLERS ============

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

# ============ HEALTH CHECK ============

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'FAQ Chatbot API',
        'version': '2.0'
    })

# ============ SERVER INFO ============

@app.route('/api/info', methods=['GET'])
def server_info():
    """Get server information"""
    return jsonify({
        'name': 'FAQ Chatbot Web UI Server',
        'version': '2.0',
        'description': 'Web-based FAQ Chatbot with NLP and ML',
        'endpoints': {
            'chat': '/api/ask [POST]',
            'suggestions': '/api/suggest [POST]',
            'search': '/api/search [GET]',
            'faq': '/api/faq/<id> [GET]',
            'list_faqs': '/api/faqs [GET]',
            'stats': '/api/stats [GET]',
            'threshold': '/api/threshold [POST]'
        },
        'technologies': ['NLTK', 'scikit-learn', 'TF-IDF', 'Cosine Similarity']
    })

# ============ MAIN ============

if __name__ == '__main__':
    print("\n" + "="*60)
    print("   FAQ CHATBOT - WEB UI SERVER")
    print("="*60)
    print("\nStarting Flask server...")
    print("\nOpen your browser to: http://localhost:5000")
    print("\nAPI Documentation:")
    print("   - GET  http://localhost:5000/api/info")
    print("   - GET  http://localhost:5000/health")
    print("\n" + "="*60 + "\n")

    # Run Flask server
    port = int(os.environ.get('PORT', 5000))
    app.run(
        host='0.0.0.0',
        port=port,
        debug=False if os.environ.get('PORT') else True,
        use_reloader=False if os.environ.get('PORT') else True
    )
