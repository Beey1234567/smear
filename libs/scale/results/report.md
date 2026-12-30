
## four

| Job | Clips | Filter | bbscale, ms per frame | Same quality | Any quality | Parts in separate files | Single command of 6.1 |
|---|---|---|---|---|---|---|---|
| 2160p to 1080p | 5 | bilinear | 1.63 | 2.20 | 2.20 | 2.38 | 2.83 |
| 2160p to 1080p | 5 | bicubic | 1.96 | 2.19 | 1.98 | 2.19 | 2.48 |
| 2160p to 1080p | 5 | lanczos | 2.14 | 2.13 | 2.07 | 2.23 | 2.42 |
| 1080p to 720p | 4 | bilinear | 0.61 | 1.65 | 1.65 | 1.66 | 2.20 |
| 1080p to 720p | 4 | bicubic | 0.66 | 1.64 | 1.64 | 1.61 | 2.05 |
| 1080p to 720p | 4 | lanczos | 0.79 | 1.69 | 1.63 | 1.66 | 2.10 |
| 1080p to 360p | 4 | bilinear | 0.40 | 1.66 | 1.66 | 1.65 | 2.73 |
| 1080p to 360p | 4 | bicubic | 0.45 | 2.49 | 1.75 | 1.75 | 2.58 |
| 1080p to 360p | 4 | lanczos | 0.52 | 2.57 | 1.66 | 1.66 | 2.49 |
| 720p to 1080p | 4 | bilinear | 1.02 | 1.34 | 1.34 | 1.09 | 1.49 |
| 720p to 1080p | 4 | bicubic | 1.01 | 1.36 | 1.36 | 1.16 | 1.52 |
| 720p to 1080p | 4 | lanczos | 1.05 | 1.39 | 1.41 | 1.22 | 1.57 |

all: 51 cases; same quality: median 1.80, 1.32 to 3.65; any: median 1.67, 1.32 to 2.31; separate files 1.66; single command of 6.1 2.42

tune: 15 cases; same quality: median 2.17, 1.36 to 3.65; any: median 1.71, 1.36 to 2.31; separate files 1.76; single command of 6.1 2.42

check: 36 cases; same quality: median 1.73, 1.32 to 2.72; any: median 1.67, 1.32 to 2.27; separate files 1.65; single command of 6.1 2.40

lanczos: 17 cases; same quality: median 2.10, 1.38 to 3.65; any: median 1.64, 1.38 to 2.13; separate files 1.68; single command of 6.1 2.38

## one

| Job | Clips | Filter | bbscale, ms per frame | Same quality | Any quality |
|---|---|---|---|---|---|
| 2160p to 1080p | 2 | bilinear | 4.69 | 1.64 | 1.64 |
| 2160p to 1080p | 2 | lanczos | 6.46 | 1.56 | 1.56 |
| 1080p to 720p | 2 | bilinear | 1.81 | 1.34 | 1.34 |
| 1080p to 720p | 2 | lanczos | 2.42 | 1.88 | 1.33 |
| 1080p to 360p | 2 | bilinear | 1.29 | 1.18 | 1.18 |
| 1080p to 360p | 2 | lanczos | 1.75 | 2.10 | 1.26 |
| 720p to 1080p | 2 | bilinear | 1.89 | 1.42 | 1.42 |
| 720p to 1080p | 2 | lanczos | 2.60 | 1.31 | 1.29 |

all: 16 cases; same quality: median 1.44, 1.17 to 2.44; any: median 1.34, 1.17 to 1.67

tune: 8 cases; same quality: median 1.57, 1.17 to 2.44; any: median 1.35, 1.17 to 1.67

check: 8 cases; same quality: median 1.39, 1.20 to 2.06; any: median 1.32, 1.20 to 1.62

lanczos: 8 cases; same quality: median 1.57, 1.31 to 2.44; any: median 1.31, 1.23 to 1.57

## pipe

| Job | Clips | Filter | bbscale, ms per frame | Same quality | Any quality |
|---|---|---|---|---|---|
| 2160p to 1080p | 1 | bilinear | 1.98 | 1.73 | 1.73 |
| 2160p to 1080p | 1 | lanczos | 2.42 | 1.56 | 1.56 |
| 1080p to 720p | 1 | bilinear | 0.90 | 1.19 | 1.19 |
| 1080p to 720p | 1 | lanczos | 1.05 | 1.29 | 1.29 |
| 720p to 1080p | 1 | bilinear | 1.44 | 1.10 | 1.10 |
| 720p to 1080p | 1 | lanczos | 1.34 | 1.19 | 1.19 |

all: 6 cases; same quality: median 1.24, 1.10 to 1.73; any: median 1.24, 1.10 to 1.73

tune: 2 cases; same quality: median 1.65, 1.56 to 1.73; any: median 1.65, 1.56 to 1.73

check: 4 cases; same quality: median 1.19, 1.10 to 1.29; any: median 1.19, 1.10 to 1.29

lanczos: 3 cases; same quality: median 1.29, 1.19 to 1.56; any: median 1.29, 1.19 to 1.56

four processors, any quality, without the time to start: median 1.49, 1.16 to 2.14

## other formats

| Format | Filter | Same quality | Any quality |
|---|---|---|---|
| yuv422p10le | bilinear | - | 1.55 |
| yuv422p10le | lanczos | 2.18 | 1.33 |
| rgb24 | bilinear | 1.61 | 1.61 |
| rgb24 | lanczos | 4.24 | 1.59 |
| gray | bilinear | 2.00 | 2.00 |
| gray | lanczos | 3.02 | 1.87 |

## every case, four processors: ms for all frames, median (range); processor seconds

| Clip | Job | Filter | bbscale | cpu | fastest of the same quality | ms | cpu | times | fastest of any | times |
|---|---|---|---|---|---|---|---|---|---|---|
| park_joy_4k | 2160p to 1080p | bilinear | 157 (132 to 185) | 0.60 | 8.1 zscale threads 1 parts 3 | 362 (309 to 416) | 1.33 | 2.31 | 8.1 zscale threads 1 parts 3 | 2.31 |
| park_joy_4k | 2160p to 1080p | bicubic | 166 (148 to 224) | 0.64 | 8.1 zscale threads 2 parts 2 | 363 (332 to 436) | 1.26 | 2.19 | 8.1 zscale threads 2 parts 2 | 2.19 |
| park_joy_4k | 2160p to 1080p | lanczos | 186 (163 to 236) | 0.72 | 6.1 zscale threads 1 parts 4 | 395 (368 to 466) | 1.49 | 2.13 | 6.1 zscale threads 1 parts 4 | 2.13 |
| crowd_run_4k | 2160p to 1080p | bilinear | 152 (129 to 171) | 0.58 | 8.1 zscale threads 2 parts 2 | 321 (287 to 380) | 1.11 | 2.12 | 8.1 zscale threads 2 parts 2 | 2.12 |
| crowd_run_4k | 2160p to 1080p | bicubic | 188 (160 to 209) | 0.73 | 8.1 zscale threads 2 parts 2 | 370 (328 to 415) | 1.29 | 1.97 | 8.1 zscale threads 2 parts 2 | 1.97 |
| crowd_run_4k | 2160p to 1080p | lanczos | 205 (195 to 225) | 0.79 | 8.1 zscale threads 2 parts 2 | 424 (393 to 477) | 1.46 | 2.06 | 8.1 zscale threads 2 parts 2 | 2.06 |
| old_town_4k | 2160p to 1080p | bilinear | 159 (144 to 216) | 0.60 | 8.1 zscale threads 2 parts 2 | 361 (309 to 452) | 1.24 | 2.27 | 8.1 zscale threads 2 parts 2 | 2.27 |
| old_town_4k | 2160p to 1080p | bicubic | 171 (163 to 204) | 0.66 | 8.1 zscale threads 2 parts 2 | 383 (355 to 424) | 1.34 | 2.24 | 8.1 zscale threads 2 parts 2 | 2.24 |
| old_town_4k | 2160p to 1080p | lanczos | 206 (175 to 249) | 0.78 | 8.1 zscale threads 2 parts 2 | 421 (397 to 498) | 1.45 | 2.05 | 8.1 zscale threads 2 parts 2 | 2.05 |
| bunny_4k | 2160p to 1080p | bilinear | 146 (116 to 161) | 0.56 | 8.1 zscale threads 2 parts 2 | 320 (278 to 365) | 1.13 | 2.20 | 8.1 zscale threads 2 parts 2 | 2.20 |
| bunny_4k | 2160p to 1080p | bicubic | 196 (180 to 217) | 0.76 | 8.1 zscale threads 2 parts 2 | 387 (340 to 439) | 1.36 | 1.98 | 8.1 zscale threads 2 parts 2 | 1.98 |
| bunny_4k | 2160p to 1080p | lanczos | 212 (174 to 235) | 0.82 | 8.1 zscale threads 2 parts 2 | 453 (376 to 495) | 1.57 | 2.13 | 8.1 zscale threads 2 parts 2 | 2.13 |
| screen_4k | 2160p to 1080p | bilinear | 165 (157 to 184) | 0.63 | 8.1 zscale threads 2 parts 2 | 353 (330 to 405) | 1.25 | 2.14 | 8.1 zscale threads 2 parts 2 | 2.14 |
| screen_4k | 2160p to 1080p | bicubic | 205 (146 to 227) | 0.73 | 8.1 scale threads 1 parts 4 | 497 (417 to 604) | 1.88 | 2.42 | 8.1 zscale threads 2 parts 1 | 1.79 |
| screen_4k | 2160p to 1080p | lanczos | 207 (184 to 225) | 0.79 | 8.1 scale threads 1 parts 4 | 755 (664 to 793) | 2.75 | 3.65 | 8.1 zscale threads 2 parts 2 | 2.07 |
| park_joy_hd | 1080p to 720p | bilinear | 196 (157 to 219) | 0.77 | 8.1 zscale threads 1 parts 3 | 314 (293 to 371) | 1.18 | 1.60 | 8.1 zscale threads 1 parts 3 | 1.60 |
| park_joy_hd | 1080p to 720p | bicubic | 230 (185 to 280) | 0.86 | 8.1 zscale threads 1 parts 3 | 348 (312 to 392) | 1.26 | 1.51 | 8.1 zscale threads 1 parts 3 | 1.51 |
| park_joy_hd | 1080p to 720p | lanczos | 236 (204 to 264) | 0.93 | 8.1 scale threads 1 parts 4 | 637 (592 to 757) | 2.37 | 2.70 | 8.1 zscale threads 1 parts 3 | 1.64 |
| park_joy_hd | 1080p to 360p | bilinear | 127 (112 to 133) | 0.49 | 8.1 zscale threads 1 parts 4 | 205 (187 to 241) | 0.78 | 1.62 | 8.1 zscale threads 1 parts 4 | 1.62 |
| park_joy_hd | 1080p to 360p | bicubic | 135 (129 to 168) | 0.52 | 8.1 scale threads 1 parts 4 | 335 (299 to 417) | 1.25 | 2.48 | 8.1 zscale threads 1 parts 3 | 1.78 |
| park_joy_hd | 1080p to 360p | lanczos | 136 (129 to 159) | 0.53 | 8.1 scale threads 1 parts 4 | 352 (316 to 431) | 1.29 | 2.59 | 8.1 zscale threads 1 parts 3 | 1.71 |
| tractor_hd | 1080p to 720p | bilinear | 164 (140 to 207) | 0.62 | 8.1 zscale threads 2 parts 2 | 298 (263 to 361) | 1.02 | 1.82 | 8.1 zscale threads 2 parts 2 | 1.82 |
| tractor_hd | 1080p to 720p | bicubic | 184 (164 to 231) | 0.72 | 8.1 zscale threads 1 parts 3 | 306 (277 to 328) | 1.13 | 1.66 | 8.1 zscale threads 1 parts 3 | 1.66 |
| tractor_hd | 1080p to 720p | lanczos | 196 (184 to 218) | 0.77 | 8.1 zscale threads 1 parts 4 | 345 (299 to 366) | 1.31 | 1.76 | 8.1 zscale threads 1 parts 4 | 1.76 |
| tractor_hd | 1080p to 360p | bilinear | 111 (102 to 143) | 0.42 | 8.1 zscale threads 1 parts 4 | 188 (161 to 216) | 0.71 | 1.70 | 8.1 zscale threads 1 parts 4 | 1.70 |
| tractor_hd | 1080p to 360p | bicubic | 119 (113 to 157) | 0.46 | 8.1 scale threads 1 parts 4 | 297 (259 to 420) | 1.08 | 2.50 | 8.1 zscale threads 1 parts 4 | 1.72 |
| tractor_hd | 1080p to 360p | lanczos | 154 (137 to 180) | 0.59 | 8.1 scale threads 1 parts 4 | 394 (343 to 438) | 1.46 | 2.56 | 8.1 zscale threads 1 parts 4 | 1.64 |
| pedestrian_hd | 1080p to 720p | bilinear | 168 (150 to 204) | 0.64 | 8.1 zscale threads 1 parts 3 | 285 (254 to 326) | 1.04 | 1.70 | 8.1 zscale threads 1 parts 3 | 1.70 |
| pedestrian_hd | 1080p to 720p | bicubic | 184 (172 to 234) | 0.72 | 8.1 zscale threads 1 parts 3 | 307 (284 to 337) | 1.12 | 1.67 | 8.1 zscale threads 1 parts 3 | 1.67 |
| pedestrian_hd | 1080p to 720p | lanczos | 236 (208 to 305) | 0.93 | 8.1 zscale threads 1 parts 4 | 381 (347 to 535) | 1.47 | 1.61 | 8.1 zscale threads 1 parts 4 | 1.61 |
| pedestrian_hd | 1080p to 360p | bilinear | 143 (114 to 158) | 0.55 | 8.1 zscale threads 1 parts 4 | 231 (198 to 312) | 0.86 | 1.61 | 8.1 zscale threads 1 parts 4 | 1.61 |
| pedestrian_hd | 1080p to 360p | bicubic | 150 (132 to 166) | 0.58 | 8.1 scale threads 1 parts 4 | 385 (362 to 464) | 1.41 | 2.56 | 8.1 zscale threads 1 parts 3 | 1.72 |
| pedestrian_hd | 1080p to 360p | lanczos | 166 (141 to 176) | 0.64 | 8.1 scale threads 1 parts 4 | 406 (358 to 510) | 1.50 | 2.44 | 8.1 zscale threads 1 parts 3 | 1.56 |
| ducks_hd | 1080p to 720p | bilinear | 204 (168 to 213) | 0.79 | 8.1 zscale threads 1 parts 3 | 322 (304 to 350) | 1.17 | 1.58 | 8.1 zscale threads 1 parts 3 | 1.58 |
| ducks_hd | 1080p to 720p | bicubic | 210 (166 to 242) | 0.82 | 8.1 zscale threads 1 parts 4 | 338 (317 to 383) | 1.26 | 1.61 | 8.1 zscale threads 1 parts 4 | 1.61 |
| ducks_hd | 1080p to 720p | lanczos | 244 (196 to 283) | 0.93 | 8.1 zscale threads 1 parts 3 | 375 (352 to 508) | 1.37 | 1.54 | 8.1 zscale threads 1 parts 3 | 1.54 |
| ducks_hd | 1080p to 360p | bilinear | 112 (108 to 127) | 0.43 | 8.1 zscale threads 1 parts 4 | 198 (171 to 249) | 0.75 | 1.78 | 8.1 zscale threads 1 parts 4 | 1.78 |
| ducks_hd | 1080p to 360p | bicubic | 136 (121 to 168) | 0.53 | 8.1 scale threads 1 parts 4 | 328 (296 to 465) | 1.20 | 2.40 | 8.1 zscale threads 1 parts 3 | 1.82 |
| ducks_hd | 1080p to 360p | lanczos | 160 (146 to 177) | 0.62 | 8.1 scale threads 1 parts 4 | 433 (360 to 466) | 1.51 | 2.72 | 8.1 zscale threads 1 parts 4 | 1.67 |
| parkrun_720 | 720p to 1080p | bilinear | 388 (369 to 410) | 1.50 | 8.1 zscale threads 1 parts 3 | 529 (495 to 664) | 1.94 | 1.36 | 8.1 zscale threads 1 parts 3 | 1.36 |
| parkrun_720 | 720p to 1080p | bicubic | 394 (359 to 431) | 1.52 | 8.1 zscale threads 2 parts 1 | 548 (487 to 738) | 1.63 | 1.39 | 8.1 zscale threads 2 parts 1 | 1.39 |
| parkrun_720 | 720p to 1080p | lanczos | 420 (379 to 557) | 1.64 | none | | | | 6.1 zscale threads 1 parts 3 | 1.45 |
| shields_720 | 720p to 1080p | bilinear | 421 (363 to 486) | 1.64 | 8.1 zscale threads 1 parts 3 | 562 (476 to 905) | 2.02 | 1.34 | 8.1 zscale threads 1 parts 3 | 1.34 |
| shields_720 | 720p to 1080p | bicubic | 455 (372 to 524) | 1.68 | 8.1 zscale threads 2 parts 1 | 605 (532 to 1036) | 1.75 | 1.33 | 8.1 zscale threads 2 parts 1 | 1.33 |
| shields_720 | 720p to 1080p | lanczos | 416 (368 to 471) | 1.60 | 8.1 zscale threads 2 parts 2 | 594 (512 to 738) | 1.98 | 1.43 | 8.1 zscale threads 2 parts 2 | 1.43 |
| mobcal_720 | 720p to 1080p | bilinear | 417 (368 to 582) | 1.58 | 8.1 zscale threads 2 parts 1 | 564 (512 to 1002) | 1.60 | 1.35 | 8.1 zscale threads 2 parts 1 | 1.35 |
| mobcal_720 | 720p to 1080p | bicubic | 414 (385 to 616) | 1.61 | 8.1 zscale threads 1 parts 3 | 560 (522 to 717) | 2.07 | 1.35 | 8.1 zscale threads 1 parts 3 | 1.35 |
| mobcal_720 | 720p to 1080p | lanczos | 479 (364 to 541) | 1.86 | 8.1 zscale threads 2 parts 2 | 662 (579 to 730) | 2.28 | 1.38 | 8.1 zscale threads 2 parts 2 | 1.38 |
| in_to_tree_720 | 720p to 1080p | bilinear | 400 (355 to 479) | 1.50 | 6.1 zscale threads 1 parts 3 | 529 (494 to 636) | 1.95 | 1.32 | 6.1 zscale threads 1 parts 3 | 1.32 |
| in_to_tree_720 | 720p to 1080p | bicubic | 394 (356 to 416) | 1.54 | 8.1 zscale threads 2 parts 2 | 540 (509 to 607) | 1.89 | 1.37 | 8.1 zscale threads 2 parts 2 | 1.37 |
| in_to_tree_720 | 720p to 1080p | lanczos | 400 (363 to 426) | 1.56 | 8.1 zscale threads 1 parts 3 | 558 (523 to 705) | 2.05 | 1.39 | 8.1 zscale threads 1 parts 3 | 1.39 |
