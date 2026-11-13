(primo-conflicts
  (version 3)
  (logic QF_LIA)
  (signature
    (declare-fun x0 () Int)
    (declare-fun x1 () Int))
  (cnf
    (clause (<= (+ (* 44 x0) (* 52 x1)) 32))
    (clause (< (+ (* 7 x0) (* (- 9) x1)) 16))
    (clause (< (+ (* (- 44) x0) (* (- 52) x1)) 41))
    (clause (<= (+ (* (- 7) x0) (* 9 x1)) (- 1))))
  (conflicts
    (conflict-lia
      (premises
        (p0 (<= (+ (* (- 7) x0) (* 9 x1)) (- 1)))
        (p1 (< (+ (* (- 44) x0) (* (- 52) x1)) 41))
        (p2 (< (+ (* 7 x0) (* (- 9) x1)) 16))
        (p3 (<= (+ (* 44 x0) (* 52 x1)) 32)))
      (proof
        (cut s0 4 (p3 1))
        (cut s1 190 (p2 13) (s0 9))
        (cut s2 13 (s1 2) (s0 1))
        (cut s3 16 (s2 9) (p2 1))
        (cut s4 95 (p1 2) (p0 1))
        (cut s5 1 (p0 1) (s4 9) (s3 16))
        (contradiction s5)))))
