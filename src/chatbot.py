"""
Main FAQ Chatbot Module
Handles conversation logic and user interactions
"""

import sys
if sys.platform.startswith('win'):
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from faq_matcher import FAQMatcher
from datetime import datetime


class FAQChatbot:
    """Interactive FAQ Chatbot"""
    
    def __init__(self, faqs_path='../data/faqs.json', threshold=0.3):
        """
        Initialize FAQ Chatbot
        
        Args:
            faqs_path (str): Path to FAQ JSON file
            threshold (float): Minimum similarity score for matching
        """
        self.matcher = FAQMatcher(faqs_path, threshold)
        self.conversation_history = []
        self.session_start = datetime.now()
    
    def process_question(self, user_input):
        """
        Process user question and return response
        
        Args:
            user_input (str): User's question
            
        Returns:
            dict: Response with answer and metadata
        """
        # Store in conversation history
        self.conversation_history.append({
            'timestamp': datetime.now(),
            'type': 'user',
            'content': user_input
        })
        
        # Find matching FAQ
        match_result = self.matcher.find_best_match(user_input)
        
        # Store response
        self.conversation_history.append({
            'timestamp': datetime.now(),
            'type': 'bot',
            'content': match_result
        })
        
        return match_result
    
    def get_suggestions(self, user_input):
        """
        Get multiple FAQ suggestions for user input
        
        Args:
            user_input (str): User's question
            
        Returns:
            list: List of top 3 matching FAQs
        """
        return self.matcher.find_top_matches(user_input, top_k=3)
    
    def get_random_faq(self):
        """
        Get a random FAQ (for suggestions)
        
        Returns:
            dict: Random FAQ
        """
        import random
        faqs = self.matcher.get_all_faqs()
        return random.choice(faqs) if faqs else None
    
    def get_conversation_history(self):
        """
        Get conversation history
        
        Returns:
            list: Conversation history
        """
        return self.conversation_history
    
    def reset_conversation(self):
        """Reset conversation history"""
        self.conversation_history = []
        self.session_start = datetime.now()
    
    def print_welcome_message(self):
        """Print welcome message"""
        print("\n" + "="*60)
        print("           Welcome to FAQ Chatbot!")
        print("="*60)
        print("Ask me any questions about our services and products.")
        print("Type 'quit' to exit, 'suggest' for suggestions, or 'help' for options.")
        print("="*60 + "\n")
    
    def print_help(self):
        """Print help menu"""
        print("\n" + "-"*60)
        print("AVAILABLE COMMANDS:")
        print("-"*60)
        print("  ask <question>     - Ask a question")
        print("  suggest            - Get random FAQ suggestions")
        print("  browse             - Browse all FAQs")
        print("  history            - Show conversation history")
        print("  help               - Show this help menu")
        print("  quit               - Exit chatbot")
        print("-"*60 + "\n")
    
    def print_faq(self, faq):
        """Print formatted FAQ"""
        print(f"\n🔹 Q: {faq['question']}")
        print(f"✓ A: {faq['answer']}")
        if 'similarity_score' in faq:
            print(f"   [Relevance: {faq['similarity_score']:.1%}]")
    
    def display_all_faqs(self):
        """Display all FAQs"""
        faqs = self.matcher.get_all_faqs()
        print("\n" + "="*60)
        print("                    All FAQs")
        print("="*60)
        for faq in faqs:
            self.print_faq(faq)
        print("\n" + "="*60 + "\n")


def run_interactive_mode():
    """Run chatbot in interactive CLI mode"""
    chatbot = FAQChatbot()
    chatbot.print_welcome_message()
    
    while True:
        try:
            user_input = input("You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() == 'quit':
                print("\nThank you for using FAQ Chatbot. Goodbye! 👋\n")
                break
            
            elif user_input.lower() == 'help':
                chatbot.print_help()
            
            elif user_input.lower() == 'browse':
                chatbot.display_all_faqs()
            
            elif user_input.lower() == 'suggest':
                print("\n" + "="*60)
                print("           Random FAQ Suggestions")
                print("="*60)
                for _ in range(3):
                    faq = chatbot.get_random_faq()
                    if faq:
                        chatbot.print_faq(faq)
                print("\n" + "="*60 + "\n")
            
            elif user_input.lower() == 'history':
                history = chatbot.get_conversation_history()
                print("\n" + "="*60)
                print("           Conversation History")
                print("="*60)
                for entry in history:
                    print(f"[{entry['timestamp'].strftime('%H:%M:%S')}] {entry['type'].upper()}: {entry['content']}")
                print("="*60 + "\n")
            
            elif user_input.lower().startswith('ask '):
                question = user_input[4:].strip()
                response = chatbot.process_question(question)
                
                print("\n" + "-"*60)
                if response['success']:
                    print(f"Bot: {response['answer']}")
                    print(f"[Matched FAQ #{response['faq_id']} with {response['similarity_score']:.1%} relevance]")
                else:
                    print(f"Bot: {response['message']}")
                    print(f"[Similarity: {response['similarity_score']:.1%}]")
                    
                    # Show suggestions
                    suggestions = chatbot.get_suggestions(question)
                    if suggestions:
                        print("\nDid you mean:")
                        for i, sugg in enumerate(suggestions, 1):
                            print(f"  {i}. {sugg['question']}")
                print("-"*60 + "\n")
            
            else:
                # Treat as question directly
                response = chatbot.process_question(user_input)
                
                print("\n" + "-"*60)
                if response['success']:
                    print(f"Bot: {response['answer']}")
                    print(f"[Matched FAQ #{response['faq_id']} with {response['similarity_score']:.1%} relevance]")
                else:
                    print(f"Bot: {response['message']}")
                    print(f"[Similarity: {response['similarity_score']:.1%}]")
                    
                    # Show suggestions
                    suggestions = chatbot.get_suggestions(user_input)
                    if suggestions:
                        print("\nDid you mean:")
                        for i, sugg in enumerate(suggestions, 1):
                            print(f"  {i}. {sugg['question']}")
                print("-"*60 + "\n")
        
        except KeyboardInterrupt:
            print("\n\nThank you for using FAQ Chatbot. Goodbye! 👋\n")
            break
        except Exception as e:
            print(f"\nError: {str(e)}")
            print("Please try again.\n")


if __name__ == '__main__':
    run_interactive_mode()
