# Table 4: RQ3, visible AI-agent credit on spec commits

## summary

| metric                                                                  |         value |
|:------------------------------------------------------------------------|--------------:|
| spec commits in window                                                  | 349153        |
| repositories                                                            |  72844        |
| share crediting an agent (Caffeine not counted)                         |      0.239545 |
| share crediting an agent (Caffeine counted)                             |      0.325582 |
| share labeled agent-credited                                            |      0.239545 |
| share labeled likely human                                              |      0.473265 |
| share labeled unknown                                                   |      0.287189 |
| repositories with at least 5 commits                                    |  14692        |
| mean per-repository agent share (repos with >= 5 commits)               |      0.236711 |
| repositories that credit an agent at least once                         |  15956        |
| share of credited commits held by the top 10% of crediting repositories |      0.599596 |

## agents

| credit_group   | agent     |   commits |   repos |   share_of_all_commits |
|:---------------|:----------|----------:|--------:|-----------------------:|
| agent          | Claude    |     74566 |   14014 |            0.213563    |
| app_builder    | Caffeine  |     29995 |   13858 |            0.0859079   |
| agent          | Copilot   |      4293 |    1341 |            0.0122955   |
| agent          | Cursor    |      2594 |     681 |            0.00742941  |
| agent          | Codex     |      1145 |     118 |            0.00327936  |
| agent          | Jules     |       603 |      95 |            0.00172704  |
| agent          | Amp       |       107 |      35 |            0.000306456 |
| agent          | OpenCode  |       101 |      18 |            0.000289271 |
| agent          | Aider     |        85 |      12 |            0.000243446 |
| agent          | Devin     |        68 |      29 |            0.000194757 |
| agent          | OpenHands |        47 |      42 |            0.000134611 |
| app_builder    | Lovable   |        45 |      20 |            0.000128883 |
| agent          | Junie     |        15 |       8 |            4.29611e-05 |
| agent          | Kilo Code |         5 |       5 |            1.43204e-05 |
| agent          | Gemini    |         5 |       5 |            1.43204e-05 |
| agent          | Trae      |         2 |       2 |            5.72815e-06 |
| agent          | v0        |         2 |       1 |            5.72815e-06 |

## via

| via     |   commits |   share_of_credited |
|:--------|----------:|--------------------:|
| trailer |     76421 |          0.913711   |
| author  |      6853 |          0.0819364  |
| marker  |       364 |          0.00435209 |

## tools

| spec_tool     |   commits |   repos |   credited |   credited_with_caffeine |      share |   share_with_caffeine |
|:--------------|----------:|--------:|-----------:|-------------------------:|-----------:|----------------------:|
| openspec      |     80360 |    8884 |      20526 |                    20526 | 0.255426   |            0.255426   |
| root_bare     |     67596 |   16913 |      19174 |                    19308 | 0.283656   |            0.285638   |
| speckit       |     54884 |   10511 |      15175 |                    15176 | 0.276492   |            0.27651    |
| docs_embedded |     40515 |    8515 |       9929 |                     9931 | 0.24507    |            0.245119   |
| adhoc_other   |     39750 |   10121 |       9868 |                     9926 | 0.248252   |            0.249711   |
| caffeine      |     29862 |   13749 |          0 |                    29845 | 0          |            0.999431   |
| specs_generic |     20821 |    3053 |       5766 |                     5766 | 0.276932   |            0.276932   |
| conductor     |      5572 |     936 |        293 |                      293 | 0.0525844  |            0.0525844  |
| claude_code   |      1865 |     761 |        979 |                      979 | 0.524933   |            0.524933   |
| moai          |      1633 |      62 |        332 |                      332 | 0.203307   |            0.203307   |
| dot_specs     |      1427 |     247 |        455 |                      455 | 0.318851   |            0.318851   |
| trae          |      1225 |     427 |          7 |                        7 | 0.00571429 |            0.00571429 |
| agent_os      |      1018 |     236 |        432 |                      432 | 0.424361   |            0.424361   |
| kitty_specs   |       993 |      65 |        466 |                      466 | 0.469285   |            0.469285   |
| codex         |       369 |      57 |          8 |                        8 | 0.0216802  |            0.0216802  |
| zenflow       |       318 |      64 |          3 |                        3 | 0.00943396 |            0.00943396 |
| specweave     |       305 |       4 |          3 |                        3 | 0.00983607 |            0.00983607 |
| opencode      |       302 |      52 |        209 |                      209 | 0.692053   |            0.692053   |
| gsd           |       263 |     178 |          4 |                        4 | 0.0152091  |            0.0152091  |
| cursor        |        71 |      50 |          9 |                        9 | 0.126761   |            0.126761   |
| kilocode      |         4 |       3 |          0 |                        0 | 0          |            0          |

## branches

| branch_prefix   |   merged_prs |
|:----------------|-------------:|
| claude          |          178 |
| codex           |          139 |
| copilot         |           14 |

## missing_rates

| definition               | status      | group          | intent   |   n_refs |   n_repos |      rate |   rate_lo |   rate_hi |
|:-------------------------|:------------|:---------------|:---------|---------:|----------:|----------:|----------:|----------:|
| any spec commit          | archived    | agent-credited | create   |    25225 |      1150 | 0.0618434 | 0.0519892 | 0.074466  |
| any spec commit          | archived    | agent-credited | modify   |    29341 |      1207 | 0.0372516 | 0.0313211 | 0.0440714 |
| any spec commit          | archived    | other          | create   |    65490 |      3150 | 0.070087  | 0.0603223 | 0.0814798 |
| any spec commit          | archived    | other          | modify   |    73644 |      3291 | 0.0463853 | 0.0290343 | 0.0763231 |
| any spec commit          | in progress | agent-credited | create   |     4281 |       540 | 0.237795  | 0.1741    | 0.316769  |
| any spec commit          | in progress | agent-credited | modify   |     3643 |       526 | 0.0430963 | 0.033341  | 0.0528998 |
| any spec commit          | in progress | other          | create   |    14337 |      1644 | 0.213992  | 0.19294   | 0.238227  |
| any spec commit          | in progress | other          | modify   |    12313 |      1655 | 0.0480793 | 0.0394279 | 0.0574332 |
| non-archive commits only | archived    | agent-credited | create   |     8153 |       571 | 0.0582608 | 0.0460117 | 0.0719364 |
| non-archive commits only | archived    | agent-credited | modify   |     9157 |       631 | 0.0339631 | 0.0253625 | 0.0441876 |
| non-archive commits only | archived    | other          | create   |    82562 |      3673 | 0.0687362 | 0.060675  | 0.0788902 |
| non-archive commits only | archived    | other          | modify   |    93828 |      3824 | 0.0447414 | 0.0305739 | 0.0684604 |
| non-archive commits only | in progress | agent-credited | create   |     3869 |       510 | 0.246058  | 0.176919  | 0.330806  |
| non-archive commits only | in progress | agent-credited | modify   |     3336 |       490 | 0.044964  | 0.0346672 | 0.0550716 |
| non-archive commits only | in progress | other          | create   |    14749 |      1684 | 0.212489  | 0.191122  | 0.23571   |
| non-archive commits only | in progress | other          | modify   |    12620 |      1701 | 0.0474643 | 0.039178  | 0.056524  |

## missing_excess

| definition               | status      | group          |    excess |   excess_lo |   excess_hi |
|:-------------------------|:------------|:---------------|----------:|------------:|------------:|
| any spec commit          | archived    | agent-credited | 0.0245918 |  0.0163622  |   0.0339133 |
| any spec commit          | archived    | other          | 0.0237017 |  0.00282144 |   0.0371588 |
| any spec commit          | in progress | agent-credited | 0.194699  |  0.13252    |   0.272958  |
| any spec commit          | in progress | other          | 0.165913  |  0.14343    |   0.190176  |
| non-archive commits only | archived    | agent-credited | 0.0242977 |  0.00978702 |   0.0390142 |
| non-archive commits only | archived    | other          | 0.0239948 |  0.00696136 |   0.0348208 |
| non-archive commits only | in progress | agent-credited | 0.201094  |  0.132816   |   0.285038  |
| non-archive commits only | in progress | other          | 0.165025  |  0.143352   |   0.188323  |

## missing_difference

| definition               | status      |   excess_agent_credited |   excess_other |   difference |   difference_lo |   difference_hi |
|:-------------------------|:------------|------------------------:|---------------:|-------------:|----------------:|----------------:|
| any spec commit          | archived    |               0.0245918 |      0.0237017 |  0.000890059 |      -0.0157549 |       0.0230415 |
| any spec commit          | in progress |               0.194699  |      0.165913  |  0.0287861   |      -0.0369297 |       0.105531  |
| non-archive commits only | archived    |               0.0242977 |      0.0239948 |  0.000302894 |      -0.018833  |       0.0220823 |
| non-archive commits only | in progress |               0.201094  |      0.165025  |  0.0360697   |      -0.0349066 |       0.118459  |

## within_repository

| status      |   repos |   mean_rate_agent_credited |   mean_rate_other |   mean_difference |   difference_lo |   difference_hi |   repos_agent_credited_higher |   repos_agent_credited_lower |   repos_tied |
|:------------|--------:|---------------------------:|------------------:|------------------:|----------------:|----------------:|------------------------------:|-----------------------------:|-------------:|
| archived    |     456 |                  0.0623195 |         0.0671152 |       -0.00479568 |     -0.0222303  |       0.0134502 |                           128 |                          140 |          188 |
| in progress |     104 |                  0.259196  |         0.194583  |        0.0646135  |     -0.00863375 |       0.1465    |                            39 |                           28 |           37 |
