(primo-conflicts
  (version 2)
  (logic QF_LRA)
  (signature (declare-fun x () Real))
  (cnf (clause (<= x 0)) (clause (> x 0)))
  (conflicts (conflict-lra ((<= x 0) 1) ((> x 0) 1))))
