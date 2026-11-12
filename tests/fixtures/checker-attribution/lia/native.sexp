(primo-conflicts
  (version 3)
  (logic QF_LIA)
  (signature (declare-fun x () Int))
  (cnf (clause (<= (* 2 x) 1)) (clause (>= x 1)))
  (conflicts (conflict-lia
    (premises (p0 (<= (* 2 x) 1)) (p1 (>= x 1)))
    (proof
      (cut c0 2 (p0 1))
      (cut c1 1 (c0 1) (p1 1))
      (contradiction c1)))))
