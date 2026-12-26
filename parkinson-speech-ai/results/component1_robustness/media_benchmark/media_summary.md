# Component 1 - real media benchmark

- ddk: 3 clean takes used; 3 skipped (clean take already fails: too_long 3)
- vowel: 73 clean takes used; 24 skipped (clean take already fails: too_long 20, clipped 3, no_features_clean 1)

| Task | Media | Voice-to-media | n | Pass | Reliable | False accept | False reject | Fail reasons |
|---|---|---|---|---|---|---|---|---|
| ddk | music | +20 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| ddk | music | +10 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| ddk | music | +5 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| ddk | music | +0 dB | 3 | 67% | 0% | 67% (3) | - (0) | wrong_task_ddk 1 |
| ddk | music | -5 dB | 3 | 67% | 0% | 67% (3) | - (0) | wrong_task_ddk 1 |
| ddk | speech | +20 dB | 3 | 100% | 33% | 100% (2) | 0% (1) | - |
| ddk | speech | +10 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| ddk | speech | +5 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| ddk | speech | +0 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| ddk | speech | -5 dB | 3 | 100% | 0% | 100% (3) | - (0) | - |
| vowel | music | +20 dB | 73 | 100% | 78% | 100% (16) | 0% (57) | - |
| vowel | music | +10 dB | 73 | 97% | 41% | 98% (43) | 3% (30) | low_snr 1, wrong_task 1 |
| vowel | music | +5 dB | 73 | 82% | 33% | 80% (49) | 12% (24) | clipped 8, low_snr 3, wrong_task 2 |
| vowel | music | +0 dB | 73 | 34% | 18% | 30% (60) | 46% (13) | clipped 32, wrong_task 8, low_snr 8 |
| vowel | music | -5 dB | 73 | 16% | 11% | 14% (65) | 62% (8) | clipped 56, wrong_task 4, low_snr 1 |
| vowel | speech | +20 dB | 73 | 100% | 78% | 100% (16) | 0% (57) | - |
| vowel | speech | +10 dB | 73 | 97% | 51% | 97% (36) | 3% (37) | clipped 1, low_quality 1 |
| vowel | speech | +5 dB | 73 | 88% | 30% | 90% (51) | 18% (22) | clipped 6, wrong_task 1, low_snr 1, low_quality 1 |
| vowel | speech | +0 dB | 73 | 48% | 19% | 39% (59) | 14% (14) | clipped 35, low_snr 2, low_quality 1 |
| vowel | speech | -5 dB | 73 | 14% | 29% | 6% (52) | 67% (21) | clipped 62, wrong_task 1 |

False accept = passed but unreliable / all unreliable (count in brackets); false reject = failed but reliable / all reliable.
