# Experiment readout
Sizes: free 21098, control 20902. Sample-ratio p=0.341; city balance p=0.492. pre_* rows are balance checks.
cm = variable contribution per assigned user (store cost excluded: it does not differ by arm). aov is among buyers only.
```
    metric      free   control     diff       lo       hi      p
pre_orders    3.4076    3.4141  -0.0065  -0.0648   0.0517 0.8257
   pre_gmv 1961.7794 1972.9106 -11.1312 -46.1879  23.9255 0.5337
 converted    0.2153    0.2118   0.0035  -0.0043   0.0114 0.3773
    orders    0.7467    0.6501   0.0966   0.0670   0.1262 0.0000
       aov  473.8930  474.3380  -0.4450  -6.4473   5.5572 0.8845
        cm   27.8211   40.2984 -12.4774 -14.1554 -10.7993 0.0000
day_orders    3.4539    3.4213   0.0326  -0.0260   0.0912 0.2752
```
## Novelty check (weekly lift)
```
grp  control  free_delivery  lift_pct
wk                                   
1       1659           2287     36.57
2       1649           2117     27.19
3       1779           2012     12.05
4       1652           1908     14.42
5       1675           1863     10.19
6       1703           1934     12.51
7       1711           1856      7.47
8       1761           1777     -0.03
```
Slope -4.26 points/week, p=0.002
## Night delivery fees actually charged
```
grp            delivery_fee
control        25.0            13589
free_delivery  0.0             15754
```
