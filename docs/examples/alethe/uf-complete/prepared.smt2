(set-logic QF_UF)
(set-info :primo-input-refs true)
    (declare-sort U 0)
    (declare-fun a () U)
    (declare-fun b () U)
    (declare-fun c () U)
    (declare-fun f (U) U)
; input.0
(assert (or (= a b) (= a c)))
; input.1
(assert (not (= (f a) (f b))))
; input.2
(assert (not (= (f a) (f c))))
(check-sat)
