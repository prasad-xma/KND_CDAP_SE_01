# Component 1 - enhancement vs the clean original (independent measures)

## Vowel: median error vs clean (F0 in %, jitter/shimmer in % points, HNR/CPPS in dB)

| Noise | Voice-to-noise | Method | n | f0_hz | jitter_pct | shimmer_pct | hnr_db | cpps_db | eGeMAPS dist | closer / worse (all 5 measures avg) | SI-SDR | STOI | PESQ | C2 same |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| room | +30 dB | none | 40 | 0.00 | 0.00 | 0.03 | 0.08 | 0.16 | 0.12 | - | 30.6 | 1.00 | 4.57 | 100% |
| room | +30 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.00 | 0.03 | 0.02 | 0.16 | 0.09 | 62% / 38% | 31.5 | 1.00 | 4.40 | 100% |
| room | +30 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.00 | 0.06 | 0.10 | 0.18 | 0.15 | 36% / 64% | 25.2 | 0.99 | 4.43 | 95% |
| room | +30 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.00 | 0.04 | 0.05 | 0.16 | 0.12 | 46% / 54% | 27.2 | 0.99 | 4.45 | 100% |
| room | +30 dB | nonstationary | 40 | 0.01 | 0.03 | 1.71 | 0.77 | 0.14 | 1.09 | 11% / 89% | 2.9 | 0.61 | 1.91 | 69% |
| room | +30 dB | wiener | 40 | 0.00 | 0.01 | 0.48 | 0.44 | 1.39 | 0.34 | 6% / 94% | 19.0 | 0.87 | 4.21 | 87% |
| room | +30 dB | rnnoise (proposal baseline) | 40 | 0.00 | 0.15 | 1.18 | 2.70 | 0.86 | 0.25 | 4% / 96% | 16.1 | 0.91 | 3.89 | 59% |
| room | +20 dB | none | 40 | 0.00 | 0.00 | 0.17 | 0.70 | 0.58 | 0.39 | - | 20.6 | 0.98 | 4.35 | 92% |
| room | +20 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.00 | 0.11 | 0.24 | 0.25 | 0.15 | 76% / 24% | 28.2 | 0.98 | 4.20 | 100% |
| room | +20 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.01 | 0.22 | 0.25 | 0.25 | 0.28 | 54% / 46% | 18.3 | 0.94 | 4.30 | 95% |
| room | +20 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.00 | 0.13 | 0.26 | 0.25 | 0.17 | 63% / 37% | 23.8 | 0.97 | 4.24 | 97% |
| room | +20 dB | nonstationary | 40 | 0.01 | 0.03 | 1.72 | 1.12 | 0.50 | 1.21 | 24% / 76% | 3.0 | 0.60 | 1.97 | 74% |
| room | +20 dB | wiener | 40 | 0.00 | 0.01 | 0.62 | 0.63 | 1.17 | 0.48 | 29% / 71% | 16.5 | 0.85 | 4.01 | 79% |
| room | +20 dB | rnnoise (proposal baseline) | 40 | 0.00 | 0.14 | 1.02 | 2.12 | 0.64 | 0.27 | 18% / 82% | 16.2 | 0.87 | 3.58 | 59% |
| room | +10 dB | none | 40 | 0.00 | 0.02 | 1.06 | 3.94 | 1.77 | 0.73 | - | 10.6 | 0.87 | 3.35 | 59% |
| room | +10 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.01 | 0.64 | 1.83 | 1.28 | 0.29 | 80% / 20% | 20.9 | 0.87 | 3.47 | 87% |
| room | +10 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.02 | 0.71 | 1.06 | 1.15 | 0.44 | 74% / 26% | 12.2 | 0.81 | 3.89 | 85% |
| room | +10 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.02 | 0.63 | 1.47 | 1.18 | 0.26 | 80% / 20% | 18.4 | 0.87 | 3.79 | 85% |
| room | +10 dB | nonstationary | 40 | 0.01 | 0.07 | 2.77 | 3.40 | 1.77 | 1.26 | 38% / 62% | 2.9 | 0.55 | 1.98 | 77% |
| room | +10 dB | wiener | 40 | 0.00 | 0.02 | 1.95 | 4.13 | 0.83 | 0.67 | 41% / 59% | 9.4 | 0.78 | 3.07 | 64% |
| room | +10 dB | rnnoise (proposal baseline) | 40 | 0.01 | 0.15 | 1.05 | 1.05 | 0.95 | 0.46 | 54% / 46% | 12.4 | 0.76 | 2.29 | 59% |
| room | +5 dB | none | 40 | 0.01 | 0.06 | 2.84 | 7.14 | 2.91 | 0.88 | - | 5.6 | 0.76 | 2.61 | 36% |
| room | +5 dB | highpass 80 Hz (current) | 40 | 0.01 | 0.05 | 1.35 | 4.07 | 2.42 | 0.41 | 78% / 22% | 16.1 | 0.76 | 2.85 | 77% |
| room | +5 dB | highpass + stationary (room clip) | 40 | 0.01 | 0.06 | 1.40 | 2.47 | 2.29 | 0.54 | 80% / 20% | 10.2 | 0.69 | 3.38 | 90% |
| room | +5 dB | highpass + stationary 0.5 (room clip) | 40 | 0.01 | 0.05 | 1.27 | 3.29 | 2.33 | 0.35 | 80% / 20% | 15.7 | 0.76 | 3.14 | 85% |
| room | +5 dB | nonstationary | 40 | 0.02 | 0.14 | 3.97 | 5.58 | 2.85 | 1.46 | 52% / 48% | 1.8 | 0.51 | 1.69 | 77% |
| room | +5 dB | wiener | 40 | 0.02 | 0.08 | 3.51 | 7.48 | 0.91 | 0.76 | 40% / 60% | 4.7 | 0.70 | 2.53 | 44% |
| room | +5 dB | rnnoise (proposal baseline) | 40 | 0.06 | 0.14 | 0.96 | 1.74 | 1.55 | 0.82 | 68% / 32% | 6.1 | 0.58 | 2.17 | 46% |
| music | +30 dB | none | 40 | 0.00 | 0.00 | 0.11 | 0.42 | 0.40 | 0.10 | - | 30.0 | 0.98 | 4.20 | 95% |
| music | +30 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.00 | 0.10 | 0.30 | 0.25 | 0.10 | 74% / 26% | 29.4 | 0.98 | 4.24 | 100% |
| music | +30 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.00 | 0.23 | 0.43 | 0.23 | 0.28 | 46% / 54% | 19.2 | 0.94 | 4.38 | 97% |
| music | +30 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.00 | 0.12 | 0.37 | 0.23 | 0.18 | 53% / 47% | 23.3 | 0.97 | 4.32 | 100% |
| music | +30 dB | nonstationary | 40 | 0.01 | 0.03 | 1.85 | 1.38 | 0.30 | 1.13 | 19% / 81% | 3.0 | 0.60 | 1.85 | 64% |
| music | +30 dB | wiener | 40 | 0.00 | 0.01 | 0.65 | 0.39 | 1.30 | 0.30 | 24% / 76% | 19.0 | 0.84 | 3.92 | 74% |
| music | +30 dB | rnnoise (proposal baseline) | 40 | 0.00 | 0.15 | 0.94 | 2.36 | 0.63 | 0.27 | 10% / 90% | 16.0 | 0.88 | 3.65 | 56% |
| music | +20 dB | none | 40 | 0.00 | 0.01 | 0.80 | 2.37 | 1.10 | 0.32 | - | 20.0 | 0.90 | 3.08 | 74% |
| music | +20 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.01 | 0.56 | 1.82 | 0.73 | 0.23 | 82% / 18% | 21.8 | 0.90 | 3.35 | 87% |
| music | +20 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.02 | 0.65 | 1.36 | 0.62 | 0.43 | 64% / 36% | 14.4 | 0.83 | 3.85 | 92% |
| music | +20 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.01 | 0.58 | 1.35 | 0.67 | 0.21 | 69% / 31% | 18.3 | 0.89 | 3.61 | 90% |
| music | +20 dB | nonstationary | 40 | 0.03 | 0.09 | 2.92 | 3.25 | 1.02 | 1.12 | 24% / 76% | 3.3 | 0.56 | 1.59 | 77% |
| music | +20 dB | wiener | 40 | 0.00 | 0.02 | 1.42 | 2.09 | 0.85 | 0.41 | 34% / 66% | 16.3 | 0.78 | 2.88 | 69% |
| music | +20 dB | rnnoise (proposal baseline) | 40 | 0.01 | 0.14 | 0.83 | 1.12 | 0.47 | 0.43 | 54% / 46% | 14.2 | 0.78 | 2.70 | 54% |
| music | +10 dB | none | 40 | 2.72 | 0.15 | 4.05 | 7.61 | 2.22 | 0.75 | - | 10.0 | 0.73 | 1.97 | 56% |
| music | +10 dB | highpass 80 Hz (current) | 40 | 1.41 | 0.09 | 3.08 | 5.54 | 1.79 | 0.64 | 80% / 20% | 12.3 | 0.73 | 2.06 | 62% |
| music | +10 dB | highpass + stationary (room clip) | 40 | 0.02 | 0.07 | 2.24 | 3.63 | 1.62 | 0.62 | 78% / 22% | 8.9 | 0.64 | 2.65 | 69% |
| music | +10 dB | highpass + stationary 0.5 (room clip) | 40 | 0.05 | 0.07 | 2.57 | 4.79 | 1.67 | 0.52 | 81% / 19% | 12.0 | 0.71 | 2.33 | 77% |
| music | +10 dB | nonstationary | 40 | 5.15 | 0.44 | 5.48 | 8.01 | 2.17 | 1.29 | 34% / 66% | 2.6 | 0.46 | 1.29 | 77% |
| music | +10 dB | wiener | 40 | 4.63 | 0.17 | 4.81 | 7.58 | 1.02 | 0.86 | 44% / 56% | 9.0 | 0.65 | 1.87 | 69% |
| music | +10 dB | rnnoise (proposal baseline) | 40 | 0.28 | 0.15 | 1.66 | 3.06 | 1.26 | 1.15 | 72% / 28% | 1.5 | 0.40 | 1.35 | 41% |
| music | +5 dB | none | 40 | 10.17 | 0.62 | 5.41 | 10.81 | 2.97 | 1.01 | - | 5.0 | 0.64 | 1.48 | 51% |
| music | +5 dB | highpass 80 Hz (current) | 40 | 11.00 | 0.50 | 4.88 | 8.18 | 2.58 | 0.85 | 76% / 24% | 7.4 | 0.64 | 1.70 | 46% |
| music | +5 dB | highpass + stationary (room clip) | 40 | 0.60 | 0.25 | 3.95 | 5.83 | 2.44 | 0.90 | 77% / 23% | 6.1 | 0.51 | 1.87 | 72% |
| music | +5 dB | highpass + stationary 0.5 (room clip) | 40 | 3.40 | 0.24 | 4.08 | 7.42 | 2.52 | 0.68 | 77% / 23% | 8.8 | 0.61 | 1.77 | 74% |
| music | +5 dB | nonstationary | 40 | 11.42 | 1.19 | 7.53 | 11.00 | 2.90 | 1.39 | 36% / 64% | -0.4 | 0.37 | 1.11 | 69% |
| music | +5 dB | wiener | 40 | 10.28 | 0.71 | 6.38 | 11.14 | 1.68 | 0.91 | 39% / 61% | 4.3 | 0.58 | 1.43 | 69% |
| music | +5 dB | rnnoise (proposal baseline) | 40 | 1.69 | 0.33 | 4.08 | 4.79 | 1.90 | 1.55 | 74% / 26% | -1.9 | 0.27 | 1.21 | 36% |
| speech | +30 dB | none | 40 | 0.00 | 0.00 | 0.14 | 0.35 | 0.30 | 0.09 | - | 30.0 | 0.96 | 4.31 | 97% |
| speech | +30 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.00 | 0.11 | 0.32 | 0.22 | 0.12 | 66% / 34% | 28.6 | 0.96 | 4.15 | 97% |
| speech | +30 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.01 | 0.44 | 0.52 | 0.19 | 0.39 | 38% / 62% | 13.5 | 0.89 | 4.28 | 92% |
| speech | +30 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.00 | 0.23 | 0.44 | 0.20 | 0.23 | 42% / 58% | 19.5 | 0.94 | 4.24 | 95% |
| speech | +30 dB | nonstationary | 40 | 0.01 | 0.04 | 1.81 | 1.20 | 0.29 | 1.00 | 18% / 82% | 2.8 | 0.56 | 1.80 | 72% |
| speech | +30 dB | wiener | 40 | 0.00 | 0.01 | 0.60 | 0.49 | 1.32 | 0.31 | 16% / 84% | 19.0 | 0.82 | 4.04 | 77% |
| speech | +30 dB | rnnoise (proposal baseline) | 40 | 0.00 | 0.14 | 1.14 | 2.24 | 0.62 | 0.28 | 10% / 90% | 15.5 | 0.88 | 3.39 | 56% |
| speech | +20 dB | none | 40 | 0.00 | 0.01 | 0.73 | 2.17 | 0.92 | 0.22 | - | 20.0 | 0.85 | 3.16 | 79% |
| speech | +20 dB | highpass 80 Hz (current) | 40 | 0.00 | 0.01 | 0.63 | 2.07 | 0.63 | 0.24 | 80% / 20% | 20.0 | 0.85 | 3.23 | 82% |
| speech | +20 dB | highpass + stationary (room clip) | 40 | 0.00 | 0.03 | 1.11 | 1.30 | 0.62 | 0.63 | 53% / 47% | 9.8 | 0.74 | 3.64 | 82% |
| speech | +20 dB | highpass + stationary 0.5 (room clip) | 40 | 0.00 | 0.01 | 0.67 | 1.73 | 0.59 | 0.34 | 64% / 36% | 16.1 | 0.83 | 3.49 | 92% |
| speech | +20 dB | nonstationary | 40 | 0.01 | 0.09 | 3.11 | 2.82 | 0.83 | 1.04 | 22% / 78% | 2.7 | 0.48 | 1.49 | 72% |
| speech | +20 dB | wiener | 40 | 0.00 | 0.02 | 1.38 | 1.85 | 0.92 | 0.35 | 33% / 67% | 16.3 | 0.74 | 3.00 | 74% |
| speech | +20 dB | rnnoise (proposal baseline) | 40 | 0.02 | 0.12 | 0.80 | 1.03 | 0.42 | 0.58 | 44% / 56% | 9.8 | 0.71 | 2.19 | 46% |
| speech | +10 dB | none | 40 | 1.17 | 0.17 | 3.47 | 6.65 | 1.83 | 0.73 | - | 10.0 | 0.64 | 2.01 | 62% |
| speech | +10 dB | highpass 80 Hz (current) | 40 | 1.04 | 0.17 | 3.39 | 6.27 | 1.63 | 0.67 | 75% / 25% | 10.5 | 0.64 | 1.94 | 64% |
| speech | +10 dB | highpass + stationary (room clip) | 40 | 0.03 | 0.19 | 2.84 | 3.85 | 1.90 | 0.96 | 66% / 34% | 5.7 | 0.53 | 1.83 | 74% |
| speech | +10 dB | highpass + stationary 0.5 (room clip) | 40 | 0.26 | 0.11 | 2.83 | 5.69 | 1.58 | 0.56 | 80% / 20% | 10.5 | 0.62 | 2.13 | 79% |
| speech | +10 dB | nonstationary | 40 | 4.89 | 0.66 | 6.40 | 7.91 | 1.78 | 1.34 | 22% / 78% | 0.6 | 0.36 | 1.15 | 64% |
| speech | +10 dB | wiener | 40 | 1.36 | 0.27 | 4.16 | 6.59 | 0.76 | 0.70 | 40% / 60% | 9.1 | 0.58 | 1.96 | 67% |
| speech | +10 dB | rnnoise (proposal baseline) | 40 | 0.58 | 0.25 | 2.43 | 3.54 | 1.09 | 1.14 | 66% / 34% | 0.8 | 0.32 | 1.21 | 33% |
| speech | +5 dB | none | 40 | 6.38 | 0.68 | 5.10 | 9.12 | 2.36 | 0.98 | - | 5.0 | 0.52 | 1.44 | 38% |
| speech | +5 dB | highpass 80 Hz (current) | 40 | 5.22 | 0.82 | 4.77 | 8.72 | 2.18 | 0.84 | 78% / 22% | 5.6 | 0.52 | 1.47 | 46% |
| speech | +5 dB | highpass + stationary (room clip) | 40 | 1.52 | 0.47 | 4.53 | 6.07 | 2.48 | 1.19 | 65% / 35% | 3.4 | 0.41 | 1.28 | 72% |
| speech | +5 dB | highpass + stationary 0.5 (room clip) | 40 | 3.00 | 0.65 | 3.88 | 8.29 | 2.14 | 0.68 | 80% / 20% | 6.1 | 0.50 | 1.52 | 79% |
| speech | +5 dB | nonstationary | 40 | 9.45 | 1.43 | 8.18 | 10.22 | 2.35 | 1.44 | 21% / 79% | -1.5 | 0.28 | 1.05 | 54% |
| speech | +5 dB | wiener | 40 | 7.97 | 0.91 | 5.20 | 9.06 | 1.10 | 0.89 | 46% / 54% | 4.4 | 0.47 | 1.44 | 51% |
| speech | +5 dB | rnnoise (proposal baseline) | 40 | 2.52 | 0.75 | 4.88 | 5.49 | 1.68 | 1.33 | 65% / 35% | -2.7 | 0.18 | 1.14 | 18% |

## Pa-ta-ka: syllable beats vs clean

| Noise | Voice-to-noise | Method | n | beat count error | beat rate error (/s) | SI-SDR | STOI | C3 within tolerance |
|---|---|---|---|---|---|---|---|---|
| room | +30 dB | none | 6 | 0.0 | 0.00 | 30.2 | 1.00 | 67% |
| room | +30 dB | highpass 80 Hz (current) | 6 | 0.0 | 0.00 | 14.2 | 1.00 | 17% |
| room | +30 dB | highpass + stationary (room clip) | 6 | 0.0 | 0.00 | 13.0 | 1.00 | 33% |
| room | +30 dB | highpass + stationary 0.5 (room clip) | 6 | 0.0 | 0.00 | 13.0 | 1.00 | 33% |
| room | +30 dB | nonstationary | 6 | 1.0 | 0.06 | 2.0 | 0.82 | 0% |
| room | +30 dB | wiener | 6 | 0.0 | 0.00 | 29.9 | 1.00 | 67% |
| room | +30 dB | rnnoise (proposal baseline) | 6 | 2.5 | 0.34 | 7.5 | 0.77 | 0% |
| room | +20 dB | none | 6 | 0.5 | 0.00 | 20.2 | 0.99 | 17% |
| room | +20 dB | highpass 80 Hz (current) | 6 | 0.5 | 0.00 | 13.8 | 0.99 | 17% |
| room | +20 dB | highpass + stationary (room clip) | 6 | 1.0 | 0.10 | 12.9 | 0.98 | 33% |
| room | +20 dB | highpass + stationary 0.5 (room clip) | 6 | 0.0 | 0.00 | 13.0 | 0.99 | 33% |
| room | +20 dB | nonstationary | 6 | 1.0 | 0.06 | 2.0 | 0.82 | 0% |
| room | +20 dB | wiener | 6 | 0.5 | 0.00 | 20.1 | 0.99 | 17% |
| room | +20 dB | rnnoise (proposal baseline) | 6 | 3.0 | 0.37 | 7.8 | 0.77 | 0% |
| room | +10 dB | none | 6 | 1.0 | 0.15 | 10.1 | 0.92 | 17% |
| room | +10 dB | highpass 80 Hz (current) | 6 | 1.0 | 0.15 | 11.1 | 0.92 | 0% |
| room | +10 dB | highpass + stationary (room clip) | 6 | 1.0 | 0.17 | 11.2 | 0.92 | 0% |
| room | +10 dB | highpass + stationary 0.5 (room clip) | 6 | 1.0 | 0.18 | 11.2 | 0.93 | 0% |
| room | +10 dB | nonstationary | 6 | 1.5 | 0.14 | 1.8 | 0.77 | 0% |
| room | +10 dB | wiener | 6 | 1.0 | 0.15 | 10.1 | 0.92 | 0% |
| room | +10 dB | rnnoise (proposal baseline) | 6 | 3.5 | 0.52 | 7.4 | 0.75 | 0% |
| room | +5 dB | none | 6 | 1.5 | 0.30 | 5.0 | 0.84 | 0% |
| room | +5 dB | highpass 80 Hz (current) | 6 | 1.5 | 0.30 | 9.1 | 0.84 | 0% |
| room | +5 dB | highpass + stationary (room clip) | 6 | 1.0 | 0.18 | 9.7 | 0.85 | 0% |
| room | +5 dB | highpass + stationary 0.5 (room clip) | 6 | 1.0 | 0.21 | 9.3 | 0.85 | 0% |
| room | +5 dB | nonstationary | 6 | 1.0 | 0.20 | 0.6 | 0.72 | 0% |
| room | +5 dB | wiener | 6 | 1.5 | 0.30 | 5.1 | 0.84 | 0% |
| room | +5 dB | rnnoise (proposal baseline) | 6 | 3.0 | 0.41 | 6.4 | 0.74 | 0% |
| music | +30 dB | none | 6 | 0.0 | 0.00 | 30.0 | 0.99 | 17% |
| music | +30 dB | highpass 80 Hz (current) | 6 | 0.0 | 0.00 | 14.1 | 0.99 | 17% |
| music | +30 dB | highpass + stationary (room clip) | 6 | 0.5 | 0.00 | 12.0 | 0.99 | 17% |
| music | +30 dB | highpass + stationary 0.5 (room clip) | 6 | 0.5 | 0.04 | 12.9 | 0.99 | 17% |
| music | +30 dB | nonstationary | 6 | 1.0 | 0.06 | 2.0 | 0.82 | 0% |
| music | +30 dB | wiener | 6 | 0.0 | 0.00 | 29.8 | 0.99 | 17% |
| music | +30 dB | rnnoise (proposal baseline) | 6 | 3.0 | 0.34 | 7.4 | 0.77 | 0% |
| music | +20 dB | none | 6 | 2.0 | 0.31 | 20.0 | 0.94 | 0% |
| music | +20 dB | highpass 80 Hz (current) | 6 | 2.0 | 0.31 | 13.4 | 0.94 | 0% |
| music | +20 dB | highpass + stationary (room clip) | 6 | 1.0 | 0.04 | 11.0 | 0.93 | 17% |
| music | +20 dB | highpass + stationary 0.5 (room clip) | 6 | 1.5 | 0.07 | 12.1 | 0.94 | 0% |
| music | +20 dB | nonstationary | 6 | 1.0 | 0.25 | 1.6 | 0.80 | 0% |
| music | +20 dB | wiener | 6 | 2.0 | 0.31 | 20.0 | 0.94 | 0% |
| music | +20 dB | rnnoise (proposal baseline) | 6 | 1.5 | 0.23 | 5.7 | 0.73 | 0% |
| music | +10 dB | none | 6 | 1.5 | 0.33 | 10.0 | 0.80 | 0% |
| music | +10 dB | highpass 80 Hz (current) | 6 | 1.5 | 0.33 | 9.7 | 0.80 | 17% |
| music | +10 dB | highpass + stationary (room clip) | 6 | 3.0 | 0.33 | 6.5 | 0.75 | 0% |
| music | +10 dB | highpass + stationary 0.5 (room clip) | 6 | 2.5 | 0.40 | 9.0 | 0.80 | 0% |
| music | +10 dB | nonstationary | 6 | 4.0 | 0.58 | 0.8 | 0.65 | 0% |
| music | +10 dB | wiener | 6 | 1.5 | 0.33 | 10.0 | 0.80 | 0% |
| music | +10 dB | rnnoise (proposal baseline) | 6 | 1.5 | 0.27 | 1.2 | 0.64 | 0% |
| music | +5 dB | none | 6 | 2.0 | 0.45 | 4.9 | 0.69 | 0% |
| music | +5 dB | highpass 80 Hz (current) | 6 | 2.0 | 0.45 | 6.2 | 0.69 | 0% |
| music | +5 dB | highpass + stationary (room clip) | 6 | 6.0 | 0.70 | 2.5 | 0.63 | 0% |
| music | +5 dB | highpass + stationary 0.5 (room clip) | 6 | 3.0 | 0.51 | 5.4 | 0.69 | 0% |
| music | +5 dB | nonstationary | 6 | 5.0 | 0.76 | -0.9 | 0.52 | 0% |
| music | +5 dB | wiener | 6 | 2.0 | 0.45 | 5.0 | 0.69 | 0% |
| music | +5 dB | rnnoise (proposal baseline) | 6 | 2.0 | 0.31 | -0.1 | 0.60 | 0% |
| speech | +30 dB | none | 6 | 0.0 | 0.03 | 30.0 | 0.99 | 17% |
| speech | +30 dB | highpass 80 Hz (current) | 6 | 0.0 | 0.03 | 14.0 | 0.99 | 0% |
| speech | +30 dB | highpass + stationary (room clip) | 6 | 1.0 | 0.10 | 12.7 | 0.98 | 0% |
| speech | +30 dB | highpass + stationary 0.5 (room clip) | 6 | 1.0 | 0.12 | 12.9 | 0.99 | 33% |
| speech | +30 dB | nonstationary | 6 | 1.0 | 0.13 | 2.0 | 0.82 | 0% |
| speech | +30 dB | wiener | 6 | 0.0 | 0.03 | 29.8 | 0.99 | 33% |
| speech | +30 dB | rnnoise (proposal baseline) | 6 | 2.0 | 0.35 | 4.3 | 0.77 | 0% |
| speech | +20 dB | none | 6 | 1.0 | 0.34 | 20.0 | 0.95 | 17% |
| speech | +20 dB | highpass 80 Hz (current) | 6 | 1.0 | 0.34 | 13.0 | 0.94 | 17% |
| speech | +20 dB | highpass + stationary (room clip) | 6 | 1.0 | 0.20 | 11.3 | 0.91 | 0% |
| speech | +20 dB | highpass + stationary 0.5 (room clip) | 6 | 2.0 | 0.35 | 12.2 | 0.94 | 0% |
| speech | +20 dB | nonstationary | 6 | 1.0 | 0.15 | 1.6 | 0.78 | 0% |
| speech | +20 dB | wiener | 6 | 1.0 | 0.37 | 20.0 | 0.95 | 17% |
| speech | +20 dB | rnnoise (proposal baseline) | 6 | 3.0 | 0.24 | 0.5 | 0.60 | 0% |
| speech | +10 dB | none | 6 | 4.5 | 0.72 | 10.0 | 0.78 | 0% |
| speech | +10 dB | highpass 80 Hz (current) | 6 | 4.5 | 0.72 | 8.2 | 0.78 | 0% |
| speech | +10 dB | highpass + stationary (room clip) | 6 | 5.5 | 0.75 | 6.1 | 0.72 | 0% |
| speech | +10 dB | highpass + stationary 0.5 (room clip) | 6 | 5.5 | 0.77 | 8.4 | 0.78 | 0% |
| speech | +10 dB | nonstationary | 6 | 8.5 | 1.09 | -0.2 | 0.59 | 0% |
| speech | +10 dB | wiener | 6 | 5.0 | 0.73 | 10.0 | 0.78 | 17% |
| speech | +10 dB | rnnoise (proposal baseline) | 6 | 8.0 | 0.96 | -1.7 | 0.48 | 0% |
| speech | +5 dB | none | 6 | 7.5 | 1.08 | 5.0 | 0.65 | 0% |
| speech | +5 dB | highpass 80 Hz (current) | 6 | 7.5 | 1.08 | 4.1 | 0.65 | 0% |
| speech | +5 dB | highpass + stationary (room clip) | 6 | 5.5 | 0.82 | 0.4 | 0.56 | 0% |
| speech | +5 dB | highpass + stationary 0.5 (room clip) | 6 | 7.0 | 1.05 | 4.2 | 0.65 | 0% |
| speech | +5 dB | nonstationary | 6 | 7.5 | 1.12 | -2.6 | 0.45 | 0% |
| speech | +5 dB | wiener | 6 | 7.5 | 1.08 | 5.0 | 0.65 | 0% |
| speech | +5 dB | rnnoise (proposal baseline) | 6 | 8.0 | 0.91 | -2.5 | 0.43 | 0% |
