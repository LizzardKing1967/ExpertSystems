import unittest
from unittest.mock import patch
from expert import ExpertSystem, review_priority
from dataset import analyze_dataset
from knowledge import RULES
from evaluation import baseline

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.expert = ExpertSystem()

    def analyze(self, rating, label, confidence, terms=2):
        ml = {'label': label, 'confidence': confidence, 'recognized_terms': terms}
        return self.expert.analyze('The jacket runs small', rating=rating, category='clothing', ml=ml)

    def test_agreement_creates_ml_fact_and_aspect(self):
        result = self.analyze(1, 'negative', .8)
        self.assertEqual(result['evidence']['rule'], 'EVIDENCE-BOTH')
        self.assertTrue(result['evidence']['eligible'])
        self.assertTrue(any(f['attribute'] == 'общая тональность' and f['value'] == 'negative' for f in result['facts']))
        self.assertTrue(any(t['id'] == 'CLO-01' for t in result['trace']))

    def test_conflicting_rating_is_not_used_for_recommendations(self):
        for rating, label in [(1, 'positive'), (5, 'negative')]:
            evidence = self.analyze(rating, label, .8)['evidence']
            self.assertTrue(evidence['conflict'])
            self.assertFalse(evidence['eligible'])

    def test_rating_and_model_can_independently_supply_evidence(self):
        self.assertEqual(self.analyze(1, None, None, 0)['evidence']['rule'], 'EVIDENCE-RATING')
        self.assertEqual(self.analyze(None, 'negative', .8)['evidence']['rule'], 'EVIDENCE-ML')
        self.assertEqual(self.analyze(None, 'negative', .4)['evidence']['rule'], 'EVIDENCE-NONE')
        self.assertEqual(self.analyze(1, 'positive', .4)['evidence']['rule'], 'EVIDENCE-RATING')

    def test_priority_counts_conflict_and_unrecognized_without_treating_it_as_negative(self):
        conflict = self.analyze(1, 'positive', .8)
        self.assertEqual(conflict['priority']['level'], 'high')
        self.assertEqual(conflict['priority']['score'], 4)
        unknown = self.analyze(None, None, None, 0)
        self.assertFalse(unknown['evidence']['eligible'])
        self.assertEqual(unknown['priority']['score'], 1)

    def test_more_negative_sentiment_increases_priority_monotonically(self):
        evidence = {'rating': None, 'ml_label':'negative', 'ml_confidence':.8, 'conflict':False, 'recognized_terms':2}
        scores = []
        for value in (0.4, -0.1, -0.3, -0.6):
            scores.append(review_priority({**evidence, 'sentiment_score':value}, [])['score'])
        self.assertEqual(scores, [0, 1, 2, 3])
        self.assertEqual(review_priority({**evidence, 'sentiment_score':None, 'recognized_terms':0}, [])['score'], 1)

    def test_rule_weights_take_maximum_without_positive_aspect_penalty(self):
        negative = {'label':'negative', 'confidence':.8, 'recognized_terms':2, 'sentiment_score':-.7}
        result = self.expert.analyze('The battery sparks and the charger is broken', rating=1, category='electronics', ml=negative)
        weights = result['priority']['matched_rule_weights']
        self.assertEqual(max(w['weight'] for w in weights), 3)
        self.assertEqual(sum(w['counted'] for w in weights), 1)
        self.assertEqual(next(r['points'] for r in result['priority']['reasons'] if r['code']=='rule_weight'), 3)
        positive = {'label':'positive', 'confidence':.9, 'recognized_terms':2, 'sentiment_score':.7}
        result = self.expert.analyze('Great battery and charger', rating=5, category='electronics', ml=positive)
        self.assertEqual(result['priority']['score'], 0)
        self.assertEqual(result['priority']['matched_rule_weights'], [])
        flagged = self.expert.analyze('Great battery email test@example.com', rating=5, category='electronics', ml=positive)
        self.assertTrue(any(x['id']=='MOD-01' for x in flagged['priority']['matched_rule_weights']))

    def test_dataset_aggregates_all_and_keeps_top_reviews(self):
        rows = ['product,text,rating'] + ['Phone,plain text,5'] * 12 + ['Phone,unknown words,1']
        csv_data = ('\n'.join(rows) + '\n').encode()
        positive = {'label':'positive', 'confidence':.8, 'recognized_terms':2}
        unknown = {'label':None, 'confidence':None, 'recognized_terms':0}
        with patch('dataset.classify_texts', return_value=[positive]*12 + [unknown]):
            result = analyze_dataset(csv_data, None)
        product = result['products'][0]
        self.assertEqual(sum(product['priority_counts'].values()), 13)
        self.assertEqual(product['priority_reviews'][0]['priority']['score'], 3)
        self.assertEqual(product['unrecognized_examples'][0]['text'], 'unknown words')
        self.assertLessEqual(len(product['priority_reviews']), 10)

    def test_new_rules_and_category_scope(self):
        self.assertEqual(len({r.id for r in RULES}), len(RULES))
        self.assertGreaterEqual(len(RULES), 60)
        clothing = self.expert.analyze('The buttons broke', category='clothing')
        electronics = self.expert.analyze('The buttons broke', category='electronics')
        self.assertTrue(any(t['id'] == 'CLO-13' for t in clothing['trace']))
        self.assertFalse(any(t['id'] == 'CLO-13' for t in electronics['trace']))

    def test_expanded_rules_match_examples_and_respect_categories(self):
        samples = [('electronics', 'The battery drains quickly', 'DEV-13'),
                   ('electronics', 'The touchscreen does not respond', 'ELEC-09'),
                   ('appliances', 'The water does not drain', 'HOME-12'),
                   ('clothing', 'The zipper gets stuck', 'CLO-21'),
                   ('clothing', 'Нитки торчат после покупки', 'CLO-20')]
        for category, text, expected in samples:
            with self.subTest(expected=expected):
                result = self.expert.analyze(text, category=category)
                self.assertIn(expected, [x['id'] for x in result['trace']])
        self.assertNotIn('HOME-12', [x['id'] for x in self.expert.analyze('The water does not drain', category='clothing')['trace']])
        self.assertNotIn('CLO-03', [x['id'] for x in self.expert.analyze('I like this outfit', category='clothing')['trace']])

    def test_baseline_abstains_without_keywords_or_with_conflicting_keywords(self):
        self.assertIsNone(baseline('The package arrived on Tuesday.'))
        self.assertIsNone(baseline('Great sound, but the charger is broken.'))
        self.assertEqual(baseline('The charger is broken.'), 'negative')

    def test_issue_aggregation_deduplicates_markers_and_separates_sellers(self):
        rows = ['seller,product,text,rating'] + ['A,Phone,battery charger cable,1']*5 + ['A,Phone,excellent battery,5']*5 + ['B,Phone,battery charger,1']
        ml = {'label':'negative', 'confidence':.8, 'recognized_terms':2, 'sentiment_score':-.7}
        positive = {'label':'positive', 'confidence':.8, 'recognized_terms':2, 'sentiment_score':.7}
        with patch('dataset.classify_texts', return_value=[ml]*5+[positive]*5+[ml]):
            data = analyze_dataset(('\n'.join(rows)+'\n').encode(), None)
        a = next(p for p in data['products'] if p['seller'] == 'A')
        issue = next(x for x in a['issues'] if x['id'] == 'power')
        self.assertEqual((issue['count'], issue['total'], issue['share'], issue['level']), (5,10,.5,'high'))
        self.assertEqual(issue['rules']['DEV-02'], 5)
        self.assertEqual(issue['rules']['DEV-03'], 5)
        b = next(p for p in data['products'] if p['seller'] == 'B')
        self.assertEqual(b['issues'][0]['count'], 1)
        self.assertEqual(b['issues'][0]['level'], 'normal')

if __name__ == '__main__':
    unittest.main()
