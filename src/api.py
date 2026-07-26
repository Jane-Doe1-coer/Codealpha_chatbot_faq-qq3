"""
API Interface for FAQ Chatbot
Can be used with Flask, FastAPI, or other web frameworks
"""

from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from faq_matcher import FAQMatcher
from datetime import datetime
import json


class FAQChatbotAPI:
    """API interface for FAQ Chatbot functionality"""
    
    def __init__(self, faqs_path='../data/faqs.json', threshold=0.3):
        """Initialize API with FAQ matcher"""
        self.matcher = FAQMatcher(faqs_path, threshold)
        self.session_id = None
    
    def create_session(self):
        """Create a new chat session"""
        self.session_id = datetime.now().isoformat()
        return {'session_id': self.session_id}
    
    def ask_question(self, question, session_id=None):
        """
        Answer a question
        
        Args:
            question (str): User's question
            session_id (str): Optional session ID for tracking
            
        Returns:
            dict: Response with answer or suggestion
        """
        if not question or not question.strip():
            return {
                'success': False,
                'error': 'Question cannot be empty',
                'timestamp': datetime.now().isoformat()
            }
        
        result = self.matcher.find_best_match(question)
        
        return {
            'success': result['success'],
            'question': question,
            'answer': result.get('answer'),
            'faq_id': result.get('faq_id'),
            'similarity_score': result['similarity_score'],
            'message': result.get('message'),
            'timestamp': datetime.now().isoformat(),
            'session_id': session_id or self.session_id
        }
    
    def get_suggestions(self, question, top_k=3):
        """
        Get FAQ suggestions for a question
        
        Args:
            question (str): User's question
            top_k (int): Number of suggestions to return
            
        Returns:
            dict: Response with suggestions
        """
        suggestions = self.matcher.find_top_matches(question, top_k)
        
        return {
            'success': True,
            'question': question,
            'suggestions': suggestions,
            'count': len(suggestions),
            'timestamp': datetime.now().isoformat()
        }
    
    def search_faq(self, keyword):
        """
        Search FAQs by keyword
        
        Args:
            keyword (str): Search keyword
            
        Returns:
            dict: Matching FAQs
        """
        if not keyword or not keyword.strip():
            return {
                'success': False,
                'error': 'Keyword cannot be empty'
            }
        
        keyword_lower = keyword.lower()
        matches = []
        
        for faq in self.matcher.get_all_faqs():
            if (keyword_lower in faq['question'].lower() or 
                keyword_lower in faq['answer'].lower()):
                matches.append(faq)
        
        return {
            'success': True,
            'keyword': keyword,
            'matches': matches,
            'count': len(matches),
            'timestamp': datetime.now().isoformat()
        }
    
    def get_faq_by_id(self, faq_id):
        """
        Get FAQ by ID
        
        Args:
            faq_id (int): FAQ ID
            
        Returns:
            dict: FAQ entry or error
        """
        for faq in self.matcher.get_all_faqs():
            if faq['id'] == faq_id:
                return {
                    'success': True,
                    'faq': faq,
                    'timestamp': datetime.now().isoformat()
                }
        
        return {
            'success': False,
            'error': f'FAQ with ID {faq_id} not found'
        }
    
    def list_all_faqs(self, skip=0, limit=None):
        """
        List all FAQs with pagination
        
        Args:
            skip (int): Number of FAQs to skip
            limit (int): Maximum number of FAQs to return
            
        Returns:
            dict: Paginated FAQ list
        """
        all_faqs = self.matcher.get_all_faqs()
        
        if limit:
            faqs = all_faqs[skip:skip + limit]
        else:
            faqs = all_faqs[skip:]
        
        return {
            'success': True,
            'faqs': faqs,
            'count': len(faqs),
            'total': len(all_faqs),
            'skip': skip,
            'limit': limit,
            'timestamp': datetime.now().isoformat()
        }
    
    def get_stats(self):
        """Get chatbot statistics"""
        all_faqs = self.matcher.get_all_faqs()
        
        return {
            'success': True,
            'total_faqs': len(all_faqs),
            'threshold': self.matcher.threshold,
            'session_id': self.session_id,
            'timestamp': datetime.now().isoformat()
        }
    
    def update_threshold(self, new_threshold):
        """
        Update similarity threshold
        
        Args:
            new_threshold (float): New threshold value (0-1)
            
        Returns:
            dict: Confirmation with new threshold
        """
        if not 0 <= new_threshold <= 1:
            return {
                'success': False,
                'error': 'Threshold must be between 0 and 1'
            }
        
        self.matcher.threshold = new_threshold
        
        return {
            'success': True,
            'threshold': new_threshold,
            'timestamp': datetime.now().isoformat()
        }


# Example usage with Flask
def create_flask_app():
    """
    Example Flask application using the API
    
    Usage:
        from flask import Flask, request, jsonify
        app = create_flask_app()
        app.run(debug=True, port=5000)
    """
    try:
        from flask import Flask, request, jsonify
        
        app = Flask(__name__)
        api = FAQChatbotAPI()
        api.create_session()
        
        @app.route('/api/ask', methods=['POST'])
        def ask_question():
            data = request.get_json()
            question = data.get('question', '')
            result = api.ask_question(question)
            return jsonify(result)
        
        @app.route('/api/suggest', methods=['POST'])
        def suggest():
            data = request.get_json()
            question = data.get('question', '')
            top_k = data.get('top_k', 3)
            result = api.get_suggestions(question, top_k)
            return jsonify(result)
        
        @app.route('/api/search', methods=['GET'])
        def search():
            keyword = request.args.get('keyword', '')
            result = api.search_faq(keyword)
            return jsonify(result)
        
        @app.route('/api/faq/<int:faq_id>', methods=['GET'])
        def get_faq(faq_id):
            result = api.get_faq_by_id(faq_id)
            return jsonify(result)
        
        @app.route('/api/faqs', methods=['GET'])
        def list_faqs():
            skip = request.args.get('skip', 0, type=int)
            limit = request.args.get('limit', None, type=int)
            result = api.list_all_faqs(skip, limit)
            return jsonify(result)
        
        @app.route('/api/stats', methods=['GET'])
        def stats():
            result = api.get_stats()
            return jsonify(result)
        
        @app.route('/api/threshold', methods=['POST'])
        def set_threshold():
            data = request.get_json()
            new_threshold = data.get('threshold', 0.3)
            result = api.update_threshold(new_threshold)
            return jsonify(result)
        
        return app
    
    except ImportError:
        print("Flask not installed. Install with: pip install flask")
        return None


if __name__ == '__main__':
    # Example: Test the API locally
    print("\n" + "="*60)
    print("    FAQ CHATBOT API TEST")
    print("="*60)
    
    api = FAQChatbotAPI()
    api.create_session()
    
    # Test 1: Ask a question
    print("\n1. Ask Question:")
    result = api.ask_question("How long does shipping take?")
    print(json.dumps(result, indent=2, default=str))
    
    # Test 2: Get suggestions
    print("\n2. Get Suggestions:")
    result = api.get_suggestions("What about returns?", top_k=2)
    print(json.dumps(result, indent=2, default=str))
    
    # Test 3: Search
    print("\n3. Search FAQs:")
    result = api.search_faq("shipping")
    print(json.dumps(result, indent=2, default=str))
    
    # Test 4: List all
    print("\n4. List All FAQs:")
    result = api.list_all_faqs(limit=2)
    print(json.dumps(result, indent=2, default=str))
    
    # Test 5: Stats
    print("\n5. Statistics:")
    result = api.get_stats()
    print(json.dumps(result, indent=2, default=str))
    
    print("\n" + "="*60 + "\n")
