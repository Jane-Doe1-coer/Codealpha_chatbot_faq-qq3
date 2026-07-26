"""
Example usage of FAQ Chatbot programmatically
Shows how to integrate the FAQ matcher in your own applications
"""

import sys
if sys.platform.startswith('win'):
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from faq_matcher import FAQMatcher
from preprocessor import TextPreprocessor


def example_basic_matching():
    """Basic example: Find best match for a question"""
    print("\n" + "="*60)
    print("EXAMPLE 1: Basic Question Matching")
    print("="*60)
    
    matcher = FAQMatcher(threshold=0.3)
    
    questions = [
        "How long does shipping take?",
        "What are your business hours?",
        "Can I return items?",
        "Do you ship internationally?",
        "What payment methods do you accept?",
        "How do I track my package?"
    ]
    
    for question in questions:
        result = matcher.find_best_match(question)
        
        if result['success']:
            print(f"\n❓ User: {question}")
            print(f"✓ Bot: {result['answer']}")
            print(f"   Relevance: {result['similarity_score']:.1%} (FAQ #{result['faq_id']})")
        else:
            print(f"\n❓ User: {question}")
            print(f"⚠ No good match found (similarity: {result['similarity_score']:.1%})")


def example_top_matches():
    """Example: Get top 3 matches for questions"""
    print("\n" + "="*60)
    print("EXAMPLE 2: Top-K Matching")
    print("="*60)
    
    matcher = FAQMatcher(threshold=0.2)
    
    question = "How do I check my order status?"
    
    print(f"\n❓ Question: {question}")
    print("\n🔝 Top 3 matches:")
    
    matches = matcher.find_top_matches(question, top_k=3)
    
    for i, match in enumerate(matches, 1):
        print(f"\n{i}. {match['question']}")
        print(f"   Answer: {match['answer']}")
        print(f"   Relevance: {match['similarity_score']:.1%}")


def example_preprocessing():
    """Example: Text preprocessing pipeline"""
    print("\n" + "="*60)
    print("EXAMPLE 3: Text Preprocessing")
    print("="*60)
    
    preprocessor = TextPreprocessor()
    
    sample_texts = [
        "How long does shipping take to my house?",
        "What are your business hours and locations?",
        "I want to return my order immediately!"
    ]
    
    for text in sample_texts:
        print(f"\n📝 Original: {text}")
        print(f"🧹 Cleaned: {preprocessor.clean_text(text)}")
        print(f"🔤 Tokens: {preprocessor.tokenize(preprocessor.clean_text(text))}")
        print(f"📊 Preprocessed: {' '.join(preprocessor.preprocess(text))}")


def example_batch_processing():
    """Example: Process multiple questions and generate report"""
    print("\n" + "="*60)
    print("EXAMPLE 4: Batch Processing & Report")
    print("="*60)
    
    matcher = FAQMatcher(threshold=0.35)
    
    user_questions = [
        "What's your customer service phone number?",
        "How do I make a purchase?",
        "Is my payment information safe?",
        "Can I change my order?",
        "Do you have physical stores?",
        "What is your return deadline?"
    ]
    
    print(f"\nProcessing {len(user_questions)} questions...")
    print("\nResults:")
    print("-" * 60)
    
    matched_count = 0
    unmatched_count = 0
    
    for i, question in enumerate(user_questions, 1):
        result = matcher.find_best_match(question)
        
        status = "✓ MATCHED" if result['success'] else "✗ UNMATCHED"
        similarity = result['similarity_score']
        
        print(f"{i}. {status} | Confidence: {similarity:.1%}")
        print(f"   Q: {question}")
        
        if result['success']:
            matched_count += 1
            print(f"   A: {result['answer'][:80]}...")
            print(f"   FAQ: #{result['faq_id']}")
        else:
            unmatched_count += 1
            suggestions = matcher.find_top_matches(question, top_k=1)
            if suggestions:
                print(f"   Suggestion: {suggestions[0]['question']}")
        print()
    
    print("-" * 60)
    print(f"\n📊 Summary:")
    print(f"   Total Questions: {len(user_questions)}")
    print(f"   Matched: {matched_count} ({matched_count/len(user_questions)*100:.0f}%)")
    print(f"   Unmatched: {unmatched_count} ({unmatched_count/len(user_questions)*100:.0f}%)")


def example_custom_threshold():
    """Example: Impact of different thresholds"""
    print("\n" + "="*60)
    print("EXAMPLE 5: Threshold Impact Analysis")
    print("="*60)
    
    question = "How much does overnight delivery cost?"
    
    thresholds = [0.1, 0.2, 0.3, 0.4, 0.5]
    
    print(f"\nQuestion: {question}")
    print("\nTesting different similarity thresholds:")
    print("-" * 60)
    
    for threshold in thresholds:
        matcher = FAQMatcher(threshold=threshold)
        result = matcher.find_best_match(question)
        
        status = "✓ Match found" if result['success'] else "✗ No match"
        similarity = result['similarity_score']
        
        print(f"Threshold {threshold:.1f}: {status} (Similarity: {similarity:.1%})")
        
        if result['success']:
            print(f"         FAQ: {result['question']}")


def example_similarity_comparison():
    """Example: Compare similarity scores for similar questions"""
    print("\n" + "="*60)
    print("EXAMPLE 6: Similarity Score Comparison")
    print("="*60)
    
    matcher = FAQMatcher(threshold=0.0)  # Show all scores
    
    base_question = "How long does shipping take?"
    
    variations = [
        "How long does shipping take?",  # Exact match
        "What's the shipping duration?",  # Paraphrase
        "How many days for delivery?",    # Different wording
        "When will I receive my order?",  # Related question
        "Do you have overnight delivery?",  # Related but different
        "What are your store hours?",  # Completely unrelated
    ]
    
    print(f"\nBase question: {base_question}")
    print("\nSimilarity scores for variations:")
    print("-" * 60)
    
    for variant in variations:
        result = matcher.find_best_match(variant)
        similarity = result['similarity_score']
        
        bar_length = int(similarity * 30)
        bar = "█" * bar_length + "░" * (30 - bar_length)
        
        print(f"{bar} {similarity:.1%} | {variant}")


if __name__ == '__main__':
    print("\n" + "="*60)
    print("    FAQ CHATBOT - USAGE EXAMPLES")
    print("="*60)
    
    # Run all examples
    example_basic_matching()
    example_top_matches()
    example_preprocessing()
    example_batch_processing()
    example_custom_threshold()
    example_similarity_comparison()
    
    print("\n" + "="*60)
    print("    ALL EXAMPLES COMPLETED")
    print("="*60 + "\n")
