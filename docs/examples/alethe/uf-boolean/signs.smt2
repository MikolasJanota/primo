(set-logic QF_UF)(declare-const p Bool)(declare-const q Bool)(assert (not (and p q)))(assert (= (and (not (not p)) q) true))(check-sat)
