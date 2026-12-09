(set-logic QF_LRA)
(set-info :primo-input-refs true)
    (declare-fun x_0 () Bool)
    (declare-fun x_1 () Real)
    (declare-fun x_2 () Real)
    (declare-fun x_3 () Real)
    (declare-fun x_4 () Real)
    (declare-fun x_5 () Bool)
    (declare-fun x_6 () Real)
    (declare-fun x_7 () Real)
    (declare-fun x_8 () Real)
    (declare-fun x_9 () Bool)
    (declare-fun x_10 () Real)
    (declare-fun x_11 () Real)
    (declare-fun x_12 () Real)
    (declare-fun x_13 () Real)
    (declare-fun x_14 () Real)
    (declare-fun x_15 () Real)
    (declare-fun x_16 () Bool)
    (declare-fun primo_cnf_0 () Bool)
    (declare-fun primo_cnf_1 () Bool)
    (declare-fun primo_cnf_2 () Bool)
    (declare-fun primo_cnf_3 () Bool)
    (declare-fun primo_cnf_4 () Bool)
    (declare-fun primo_cnf_5 () Bool)
    (declare-fun primo_cnf_6 () Bool)
    (declare-fun primo_cnf_7 () Bool)
    (declare-fun primo_cnf_8 () Bool)
    (declare-fun primo_cnf_9 () Bool)
    (declare-fun primo_cnf_10 () Bool)
    (declare-fun primo_cnf_11 () Bool)
    (declare-fun primo_cnf_12 () Bool)
    (declare-fun primo_cnf_13 () Bool)
    (declare-fun primo_cnf_14 () Bool)
    (declare-fun primo_cnf_15 () Bool)
    (declare-fun primo_cnf_16 () Bool)
    (declare-fun primo_cnf_17 () Bool)
    (declare-fun primo_cnf_18 () Bool)
    (declare-fun primo_cnf_19 () Bool)
    (declare-fun primo_cnf_20 () Bool)
    (declare-fun primo_cnf_21 () Bool)
    (declare-fun primo_cnf_22 () Bool)
    (declare-fun primo_cnf_23 () Bool)
    (declare-fun primo_cnf_24 () Bool)
; input.0
(assert (<= x_14 1))
; input.1
(assert (<= 0 x_14))
; input.2
(assert (<= x_7 1))
; input.3
(assert (<= 0 x_7))
; input.4
(assert (not x_0))
; input.5
(assert (not (< x_13 0)))
; input.6
(assert (or (not primo_cnf_0) (<= x_7 1)))
; input.7
(assert (or (not primo_cnf_0) (<= 1 x_7)))
; input.8
(assert (or primo_cnf_0 (not (<= x_7 1)) (not (<= 1 x_7))))
; input.9
(assert (or (not primo_cnf_1) (<= x_14 0)))
; input.10
(assert (or (not primo_cnf_1) (<= 0 x_14)))
; input.11
(assert (or primo_cnf_1 (not (<= x_14 0)) (not (<= 0 x_14))))
; input.12
(assert (or (not primo_cnf_0) primo_cnf_1))
; input.13
(assert (or (not primo_cnf_2) (<= x_14 1)))
; input.14
(assert (or (not primo_cnf_2) (<= 1 x_14)))
; input.15
(assert (or primo_cnf_2 (not (<= x_14 1)) (not (<= 1 x_14))))
; input.16
(assert (or primo_cnf_0 primo_cnf_2))
; input.17
(assert (or (not primo_cnf_3) (<= x_15 0)))
; input.18
(assert (or (not primo_cnf_3) (<= 0 x_15)))
; input.19
(assert (or (not primo_cnf_3) (<= x_7 0)))
; input.20
(assert (or (not primo_cnf_3) (<= 0 x_7)))
; input.21
(assert (or (not primo_cnf_3) (not x_9)))
; input.22
(assert (or (not primo_cnf_3) x_16))
; input.23
(assert (or (not primo_cnf_3) (<= x_10 0)))
; input.24
(assert (or (not primo_cnf_3) (<= 0 x_10)))
; input.25
(assert (or (not primo_cnf_3) (<= x_12 x_4)))
; input.26
(assert (or (not primo_cnf_3) (<= x_4 x_12)))
; input.27
(assert (or (not primo_cnf_3) (<= x_11 x_3)))
; input.28
(assert (or (not primo_cnf_3) (<= x_3 x_11)))
; input.29
(assert (or primo_cnf_3 (not (<= x_15 0)) (not (<= 0 x_15)) (not (<= x_7 0)) (not (<= 0 x_7)) x_9 (not x_16) (not (<= x_10 0)) (not (<= 0 x_10)) (not (<= x_12 x_4)) (not (<= x_4 x_12)) (not (<= x_11 x_3)) (not (<= x_3 x_11))))
; input.30
(assert (or (not primo_cnf_4) (<= x_15 1)))
; input.31
(assert (or (not primo_cnf_4) (<= 1 x_15)))
; input.32
(assert (or (not primo_cnf_4) (<= x_7 0)))
; input.33
(assert (or (not primo_cnf_4) (<= 0 x_7)))
; input.34
(assert (or (not primo_cnf_4) x_9))
; input.35
(assert (or (not primo_cnf_4) (not (< x_1 30))))
; input.36
(assert (or (not primo_cnf_4) (not x_16)))
; input.37
(assert (or (not primo_cnf_4) (<= x_10 0)))
; input.38
(assert (or (not primo_cnf_4) (<= 0 x_10)))
; input.39
(assert (or (not primo_cnf_4) (<= x_12 x_4)))
; input.40
(assert (or (not primo_cnf_4) (<= x_4 x_12)))
; input.41
(assert (or (not primo_cnf_4) (<= x_11 x_3)))
; input.42
(assert (or (not primo_cnf_4) (<= x_3 x_11)))
; input.43
(assert (or primo_cnf_4 (not (<= x_15 1)) (not (<= 1 x_15)) (not (<= x_7 0)) (not (<= 0 x_7)) (not x_9) (< x_1 30) x_16 (not (<= x_10 0)) (not (<= 0 x_10)) (not (<= x_12 x_4)) (not (<= x_4 x_12)) (not (<= x_11 x_3)) (not (<= x_3 x_11))))
; input.44
(assert (or (not x_9) primo_cnf_5))
; input.45
(assert (or (not (<= (+ x_1 x_6) 1)) primo_cnf_5))
; input.46
(assert (or (not primo_cnf_5) x_9 (<= (+ x_1 x_6) 1)))
; input.47
(assert (or (not primo_cnf_6) (<= x_11 x_3)))
; input.48
(assert (or (not primo_cnf_6) (<= x_3 x_11)))
; input.49
(assert (or primo_cnf_6 (not (<= x_11 x_3)) (not (<= x_3 x_11))))
; input.50
(assert (or x_9 primo_cnf_7))
; input.51
(assert (or (not primo_cnf_6) primo_cnf_7))
; input.52
(assert (or (not primo_cnf_7) (not x_9) primo_cnf_6))
; input.53
(assert (or (not primo_cnf_8) (<= x_11 (+ x_3 x_6))))
; input.54
(assert (or (not primo_cnf_8) (<= (+ x_3 x_6) x_11)))
; input.55
(assert (or primo_cnf_8 (not (<= x_11 (+ x_3 x_6))) (not (<= (+ x_3 x_6) x_11))))
; input.56
(assert (or (not x_9) primo_cnf_9))
; input.57
(assert (or (not primo_cnf_8) primo_cnf_9))
; input.58
(assert (or (not primo_cnf_9) x_9 primo_cnf_8))
; input.59
(assert (or x_16 primo_cnf_10))
; input.60
(assert (or (not x_9) primo_cnf_10))
; input.61
(assert (or (not primo_cnf_10) (not x_16) x_9))
; input.62
(assert (or x_9 primo_cnf_11))
; input.63
(assert (or (not x_16) primo_cnf_11))
; input.64
(assert (or (not primo_cnf_11) (not x_9) x_16))
; input.65
(assert (or (not primo_cnf_12) (<= x_15 2)))
; input.66
(assert (or (not primo_cnf_12) (<= 2 x_15)))
; input.67
(assert (or (not primo_cnf_12) (<= x_7 1)))
; input.68
(assert (or (not primo_cnf_12) (<= 1 x_7)))
; input.69
(assert (or (not primo_cnf_12) (not (< x_6 0))))
; input.70
(assert (or (not primo_cnf_12) primo_cnf_5))
; input.71
(assert (or (not primo_cnf_12) (<= x_10 (+ x_1 x_6))))
; input.72
(assert (or (not primo_cnf_12) (<= (+ x_1 x_6) x_10)))
; input.73
(assert (or (not primo_cnf_12) (<= x_12 (+ x_4 x_6))))
; input.74
(assert (or (not primo_cnf_12) (<= (+ x_4 x_6) x_12)))
; input.75
(assert (or (not primo_cnf_12) primo_cnf_7))
; input.76
(assert (or (not primo_cnf_12) primo_cnf_9))
; input.77
(assert (or (not primo_cnf_12) primo_cnf_10))
; input.78
(assert (or (not primo_cnf_12) primo_cnf_11))
; input.79
(assert (or primo_cnf_12 (not (<= x_15 2)) (not (<= 2 x_15)) (not (<= x_7 1)) (not (<= 1 x_7)) (< x_6 0) (not primo_cnf_5) (not (<= x_10 (+ x_1 x_6))) (not (<= (+ x_1 x_6) x_10)) (not (<= x_12 (+ x_4 x_6))) (not (<= (+ x_4 x_6) x_12)) (not primo_cnf_7) (not primo_cnf_9) (not primo_cnf_10) (not primo_cnf_11)))
; input.80
(assert (or primo_cnf_3 primo_cnf_4 primo_cnf_12))
; input.81
(assert (not (< x_6 0)))
; input.82
(assert (or (not primo_cnf_13) (<= x_7 0)))
; input.83
(assert (or (not primo_cnf_13) (<= 0 x_7)))
; input.84
(assert (or primo_cnf_13 (not (<= x_7 0)) (not (<= 0 x_7))))
; input.85
(assert (or (not x_5) primo_cnf_13))
; input.86
(assert (or x_5 primo_cnf_0))
; input.87
(assert (or (not primo_cnf_14) (<= x_8 0)))
; input.88
(assert (or (not primo_cnf_14) (<= 0 x_8)))
; input.89
(assert (or (not primo_cnf_14) (not x_5)))
; input.90
(assert (or (not primo_cnf_14) (not x_0)))
; input.91
(assert (or (not primo_cnf_14) x_9))
; input.92
(assert (or (not primo_cnf_14) (<= x_1 0)))
; input.93
(assert (or (not primo_cnf_14) (<= 0 x_1)))
; input.94
(assert (or (not primo_cnf_14) (<= x_4 0)))
; input.95
(assert (or (not primo_cnf_14) (<= 0 x_4)))
; input.96
(assert (or (not primo_cnf_14) (<= x_3 0)))
; input.97
(assert (or (not primo_cnf_14) (<= 0 x_3)))
; input.98
(assert (or primo_cnf_14 (not (<= x_8 0)) (not (<= 0 x_8)) x_5 x_0 (not x_9) (not (<= x_1 0)) (not (<= 0 x_1)) (not (<= x_4 0)) (not (<= 0 x_4)) (not (<= x_3 0)) (not (<= 0 x_3))))
; input.99
(assert (or (not x_0) primo_cnf_15))
; input.100
(assert (or (not (<= x_2 1)) primo_cnf_15))
; input.101
(assert (or (not primo_cnf_15) x_0 (<= x_2 1)))
; input.102
(assert (or (not primo_cnf_16) (<= x_3 0)))
; input.103
(assert (or (not primo_cnf_16) (<= 0 x_3)))
; input.104
(assert (or primo_cnf_16 (not (<= x_3 0)) (not (<= 0 x_3))))
; input.105
(assert (or x_0 primo_cnf_17))
; input.106
(assert (or (not primo_cnf_16) primo_cnf_17))
; input.107
(assert (or (not primo_cnf_17) (not x_0) primo_cnf_16))
; input.108
(assert (or (not primo_cnf_18) (<= x_3 x_2)))
; input.109
(assert (or (not primo_cnf_18) (<= x_2 x_3)))
; input.110
(assert (or primo_cnf_18 (not (<= x_3 x_2)) (not (<= x_2 x_3))))
; input.111
(assert (or (not x_0) primo_cnf_19))
; input.112
(assert (or (not primo_cnf_18) primo_cnf_19))
; input.113
(assert (or (not primo_cnf_19) x_0 primo_cnf_18))
; input.114
(assert (or x_9 primo_cnf_20))
; input.115
(assert (or (not x_0) primo_cnf_20))
; input.116
(assert (or (not primo_cnf_20) (not x_9) x_0))
; input.117
(assert (or x_0 primo_cnf_21))
; input.118
(assert (or (not x_9) primo_cnf_21))
; input.119
(assert (or (not primo_cnf_21) (not x_0) x_9))
; input.120
(assert (or (not primo_cnf_22) (<= x_8 2)))
; input.121
(assert (or (not primo_cnf_22) (<= 2 x_8)))
; input.122
(assert (or (not primo_cnf_22) x_5))
; input.123
(assert (or (not primo_cnf_22) (not (< x_2 0))))
; input.124
(assert (or (not primo_cnf_22) primo_cnf_15))
; input.125
(assert (or (not primo_cnf_22) (<= x_1 x_2)))
; input.126
(assert (or (not primo_cnf_22) (<= x_2 x_1)))
; input.127
(assert (or (not primo_cnf_22) (<= x_4 x_2)))
; input.128
(assert (or (not primo_cnf_22) (<= x_2 x_4)))
; input.129
(assert (or (not primo_cnf_22) primo_cnf_17))
; input.130
(assert (or (not primo_cnf_22) primo_cnf_19))
; input.131
(assert (or (not primo_cnf_22) primo_cnf_20))
; input.132
(assert (or (not primo_cnf_22) primo_cnf_21))
; input.133
(assert (or primo_cnf_22 (not (<= x_8 2)) (not (<= 2 x_8)) (not x_5) (< x_2 0) (not primo_cnf_15) (not (<= x_1 x_2)) (not (<= x_2 x_1)) (not (<= x_4 x_2)) (not (<= x_2 x_4)) (not primo_cnf_17) (not primo_cnf_19) (not primo_cnf_20) (not primo_cnf_21)))
; input.134
(assert (or primo_cnf_14 primo_cnf_22))
; input.135
(assert (or (not primo_cnf_23) (not (< x_12 60))))
; input.136
(assert (or (not primo_cnf_23) (not (<= (* 20 x_11) x_12))))
; input.137
(assert (or primo_cnf_23 (< x_12 60) (<= (* 20 x_11) x_12)))
; input.138
(assert (or (not primo_cnf_24) (not (< x_4 60))))
; input.139
(assert (or (not primo_cnf_24) (not (<= (* 20 x_3) x_4))))
; input.140
(assert (or primo_cnf_24 (< x_4 60) (<= (* 20 x_3) x_4)))
; input.141
(assert (or primo_cnf_23 primo_cnf_24))
(check-sat)
