(set-logic QF_LRA)
(declare-const a Bool)
(assert (not (or a true)))
(check-sat)
