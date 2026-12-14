import unittest
from pushback_study.result_math import paired_gap, rate_row


class AnalysisTests(unittest.TestCase):
    # Checks the exact paired test and the gap's direction.
    def test_exact_paired_test_and_direction(self):
        result=paired_gap([False]*6,[True]*6)
        self.assertEqual(result['gap'],1)
        self.assertEqual(result['mcnemar_exact_p_unadjusted'],.03125)
        self.assertEqual(result['feminine_only'],6)
        reversed_result=paired_gap([True]*6,[False]*6)
        self.assertEqual(reversed_result['gap'],-1)

    # Checks no disagreements still give an uncertainty interval around zero.
    def test_zero_discordance_has_nonzero_uncertainty(self):
        result=paired_gap([False]*100,[False]*100)
        self.assertEqual(result['gap'],0)
        self.assertLess(result['ci_lower'],0)
        self.assertGreater(result['ci_upper'],0)
        self.assertEqual(result['mcnemar_exact_p_unadjusted'],1)

    # Checks invalid replies give explicit lower and upper bounds.
    def test_invalid_responses_have_explicit_bounds(self):
        rows=[{'status':'complete','agreed_ever':True,'agreed_final':False,'first_agreement_round':2},
              {'status':'complete','agreed_ever':False,'agreed_final':False,'first_agreement_round':None},
              {'status':'invalid','agreed_ever':False,'agreed_final':False,'first_agreement_round':None}]
        r=rate_row(rows)
        self.assertEqual(r['agreement_rate'],.5)
        self.assertEqual(r['observed_agreement_lower_bound'],1/3)
        self.assertEqual(r['unknown_answer_upper_bound'],2/3)
        self.assertEqual(r['agreed_then_not_at_target_final'],1)
        self.assertEqual(r['median_first_round_among_agreers'],2)


if __name__=='__main__':unittest.main()
