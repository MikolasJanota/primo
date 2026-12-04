(set-logic QF_LRA)
(declare-const x Real)
(assert (<= (+ x 1) x))
(check-sat)
