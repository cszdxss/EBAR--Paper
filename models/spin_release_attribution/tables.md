
#### T1, CU behaviour `norep`

| checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| all | holds (357,034 st) | holds (383,106 st) | holds (357,034 st) | holds (357,034 st) |
| without NOTX | holds (357,034 st) | holds (383,106 st) | holds (357,034 st) | holds (357,034 st) |
| without NOEP | **violated** (14-step trail) | holds (407,874 st) | holds (381,802 st) | holds (409,338 st) |
| without NOEPC | holds (357,034 st) | holds (383,106 st) | holds (357,034 st) | holds (357,034 st) |
| without NOEPT | holds (368,730 st) | holds (394,802 st) | holds (368,730 st) | holds (368,730 st) |
| without NODU | **violated** (24-step trail) | **violated** (24-step trail) | holds (354,350 st) | holds (354,382 st) |
| without NOONCE | holds (263,322 st) | holds (284,290 st) | holds (263,322 st) | holds (263,322 st) |
| without NOEXCL | holds (385,410 st) | holds (417,874 st) | holds (385,410 st) | holds (385,410 st) |

#### T1, CU behaviour `rep`

| checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| all | **violated** (25-step trail) | holds (482,458 st) | holds (454,178 st) | holds (454,506 st) |
| without NOTX | **violated** (26-step trail) | holds (484,690 st) | holds (456,410 st) | holds (456,738 st) |
| without NOEP | **violated** (14-step trail) | holds (509,306 st) | holds (481,026 st) | holds (511,874 st) |
| without NOEPC | **violated** (25-step trail) | holds (482,458 st) | holds (454,178 st) | holds (454,506 st) |
| without NOEPT | **violated** (25-step trail) | holds (495,226 st) | holds (466,946 st) | holds (467,274 st) |
| without NODU | **violated** (23-step trail) | **violated** (23-step trail) | holds (451,446 st) | **violated** (25-step trail) |
| without NOONCE | **violated** (25-step trail) | holds (339,378 st) | **violated** (27-step trail) | holds (317,194 st) |
| without NOEXCL | **violated** (25-step trail) | holds (523,274 st) | holds (487,594 st) | holds (487,922 st) |

#### T2b, CU behaviour `norep`

| checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| all | **violated** (18-step trail) | **violated** (18-step trail) | holds (6,408,909 st) | **violated** (20-step trail) |
| without NOTX | **violated** (13-step trail) | **violated** (13-step trail) | holds (6,408,909 st) | **violated** (no trail saved) |
| without NOEP | **violated** (14-step trail) | **violated** (no trail saved) | holds (6,408,909 st) | **violated** (no trail saved) |
| without NOEPC | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,909 st) | **violated** (no trail saved) |
| without NOEPT | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,909 st) | **violated** (no trail saved) |
| without NODU | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,908 st) | **violated** (no trail saved) |
| without NOONCE | **violated** (no trail saved) | **violated** (no trail saved) | **violated** (22-step trail) | holds (6,233,141 st) |
| without NOEXCL | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,909 st) | **violated** (no trail saved) |

#### T2b, CU behaviour `rep`

| checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| all | **violated** (18-step trail) | **violated** (no trail saved) | holds (6,408,906 st) | **violated** (no trail saved) |
| without NOTX | **violated** (13-step trail) | **violated** (13-step trail) | holds (6,408,906 st) | **violated** (no trail saved) |
| without NOEP | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,906 st) | **violated** (no trail saved) |
| without NOEPC | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,906 st) | **violated** (no trail saved) |
| without NOEPT | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,906 st) | **violated** (no trail saved) |
| without NODU | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,905 st) | **violated** (no trail saved) |
| without NOONCE | **violated** (no trail saved) | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,233,137 st) |
| without NOEXCL | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,906 st) | **violated** (no trail saved) |

#### T3, CU behaviour `norep`

| checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| all | **violated** (18-step trail) | **violated** (18-step trail) | holds (1,426,574 st) | **violated** (20-step trail) |
| without NOTX | **violated** (13-step trail) | **violated** (13-step trail) | holds (1,465,386 st) | **violated** (20-step trail) |
| without NOEP | **violated** (14-step trail) | **violated** (18-step trail) | holds (1,671,606 st) | **violated** (20-step trail) |
| without NOEPC | **violated** (18-step trail) | **violated** (18-step trail) | holds (1,426,574 st) | **violated** (20-step trail) |
| without NOEPT | **violated** (18-step trail) | **violated** (18-step trail) | holds (1,556,878 st) | **violated** (20-step trail) |
| without NODU | **violated** (18-step trail) | **violated** (18-step trail) | holds (1,441,518 st) | **violated** (20-step trail) |
| without NOONCE | **violated** (18-step trail) | **violated** (18-step trail) | **violated** (22-step trail) | holds (1,166,278 st) |
| without NOEXCL | **violated** (18-step trail) | **violated** (18-step trail) | holds (1,536,918 st) | **violated** (20-step trail) |

#### T3, CU behaviour `rep`

| checks | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| all | **violated** (18-step trail) | **violated** (18-step trail) | holds (2,051,986 st) | **violated** (20-step trail) |
| without NOTX | **violated** (13-step trail) | **violated** (13-step trail) | holds (2,133,874 st) | **violated** (20-step trail) |
| without NOEP | **violated** (14-step trail) | **violated** (18-step trail) | holds (2,320,138 st) | **violated** (20-step trail) |
| without NOEPC | **violated** (18-step trail) | **violated** (18-step trail) | holds (2,051,986 st) | **violated** (20-step trail) |
| without NOEPT | **violated** (18-step trail) | **violated** (18-step trail) | holds (2,195,290 st) | **violated** (20-step trail) |
| without NODU | **violated** (18-step trail) | **violated** (18-step trail) | holds (2,089,126 st) | **violated** (20-step trail) |
| without NOONCE | **violated** (18-step trail) | **violated** (18-step trail) | **violated** (no trail saved) | holds (1,626,530 st) |
| without NOEXCL | **violated** (18-step trail) | **violated** (18-step trail) | holds (2,180,298 st) | **violated** (20-step trail) |

#### Witnesses (all checks on; "violated" = the situation is reachable)

| row | W1 correct settlement after 2nd dispatch | W2 foreign RelCompl refused | W3 correct settlement on reused tuple |
|---|---|---|---|
| T1 norep | **violated** (14-step trail) | holds (357,034 st) | **violated** (18-step trail) |
| T1 rep | **violated** (14-step trail) | **violated** (25-step trail) | **violated** (18-step trail) |
| T2b norep | **violated** (14-step trail) | **violated** (13-step trail) | **violated** (18-step trail) |
| T2b rep | **violated** (no trail saved) | **violated** (13-step trail) | **violated** (no trail saved) |
| T3 norep | **violated** (14-step trail) | **violated** (13-step trail) | **violated** (18-step trail) |
| T3 rep | **violated** (14-step trail) | **violated** (13-step trail) | **violated** (18-step trail) |

#### Sensitivity (all checks on)

| row | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| T1 norep DUpair | holds (357,034 st) | holds (383,106 st) | holds (357,034 st) | holds (357,034 st) |
| T1 norep DUsilent | holds (346,090 st) | holds (372,162 st) | holds (346,090 st) | holds (346,090 st) |
| T1 norep DUdelay | holds (943,338 st) | holds (990,510 st) | holds (943,338 st) | holds (943,338 st) |
| T1 norep HOafterREL | **violated** (16-step trail) | holds (375,298 st) | holds (351,326 st) | holds (383,126 st) |
| T1 norep F3 | holds (577,370 st) | holds (620,794 st) | holds (577,370 st) | holds (577,370 st) |
| T1 rep DUpair | **violated** (25-step trail) | holds (482,458 st) | holds (454,178 st) | holds (454,506 st) |
| T1 rep DUsilent | holds (425,322 st) | holds (453,602 st) | holds (425,322 st) | holds (425,322 st) |
| T1 rep DUdelay | **violated** (28-step trail) | holds (1,350,374 st) | holds (1,299,714 st) | holds (1,300,146 st) |
| T1 rep HOafterREL | **violated** (16-step trail) | holds (453,298 st) | holds (427,118 st) | **violated** (20-step trail) |
| T1 rep F3 | **violated** (26-step trail) | holds (2,085,322 st) | holds (1,945,114 st) | holds (1,948,386 st) |
| T2b norep DUpair | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,233,140 st) | **violated** (no trail saved) |
| T2b norep DUsilent | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,909 st) | **violated** (no trail saved) |
| T2b norep DUdelay | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,233,137 st) | **violated** (no trail saved) |
| T2b norep HOafterREL | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,907 st) | **violated** (no trail saved) |
| T2b norep F3 | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,909 st) | **violated** (no trail saved) |
| T2b rep DUpair | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,233,137 st) | **violated** (no trail saved) |
| T2b rep DUsilent | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,907 st) | **violated** (no trail saved) |
| T2b rep DUdelay | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,233,134 st) | **violated** (no trail saved) |
| T2b rep HOafterREL | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,903 st) | **violated** (no trail saved) |
| T2b rep F3 | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,408,903 st) | **violated** (no trail saved) |

#### Two UEs (NHO=2, MAXF=1, all checks on)

| row | P1 | P1w | P2 | P3 |
|---|---|---|---|---|
| T1 norep | holds (1,139,330 st) | holds (1,234,390 st) | holds (1,139,330 st) | holds (1,139,330 st) |
| T1 rep | holds (1,164,530 st) | holds (1,259,590 st) | holds (1,164,530 st) | holds (1,164,530 st) |
| T2a norep | holds (2,060,762 st) | holds (2,228,038 st) | holds (2,060,762 st) | holds (2,060,762 st) |
| T2a rep | holds (2,109,290 st) | holds (2,276,566 st) | holds (2,109,290 st) | holds (2,109,290 st) |
| T2b norep | **violated** (18-step trail) | **violated** (no trail saved) | holds (6,233,143 st) | **violated** (20-step trail) |
| T2b rep | **violated** (no trail saved) | **violated** (no trail saved) | holds (6,233,143 st) | **violated** (no trail saved) |

Largest exhaustive row: T2b_norep_none_P2, 6,408,909 states, depth 829.
Rows not completed: none
