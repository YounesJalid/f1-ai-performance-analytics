# State Of The Art - AI In Sports And Formula 1 Performance

## AI In Sports Performance Optimization

AI is widely used in sport to analyze performance, detect patterns, estimate fatigue, and personalize recommendations. Common methods include regression, classification, time-series analysis, and ensemble models such as Random Forests.

## AI In Formula 1 Strategy

Formula 1 strategy depends on tyre degradation, traffic, pit stop timing, weather, safety cars, and track position. Teams use telemetry and simulation to decide whether a driver should push, conserve tyres, pit, or switch compounds.

## Telemetry-Based Decision Making

Telemetry provides high-frequency signals such as speed, throttle, brake usage, RPM, DRS, and distance. These signals help estimate driver behavior, car performance, and stress conditions during a stint.

## Tyre Degradation Prediction

Tyre degradation is usually estimated from tyre age, lap-time evolution, compound, track temperature, speed loss, and consistency. Public data does not expose the full internal tyre model used by teams, so this MVP uses simplified public features.

## Weather Impact In Race Strategy

Rainfall, track temperature, humidity, and wind influence tyre choice, pit timing, degradation, and accident risk. Strategy systems must react quickly when weather risk increases.

## Fatigue And Overload Estimation With Proxy Data

In many sports, fatigue analysis uses heart rate, training load, recovery, sleep, and medical data. These are not publicly available for F1 drivers. Therefore, this project estimates driver fatigue and physical overload risk with proxy variables: race duration, braking intensity, high-speed exposure, lap inconsistency, heat stress, tyre degradation, and performance drop.

## Why Real Medical/Biometric F1 Data Is Not Public

Driver biometric data is sensitive personal health information. It is usually private, team-owned, or protected for ethical, competitive, and legal reasons. Open datasets such as FastF1 focus on timing and telemetry, not medical measurements.

## Why This MVP Uses Public Telemetry Proxies

The university MVP must be reproducible with open data. Public telemetry proxies provide a scientifically honest way to demonstrate overload-risk estimation without inventing fake real-world medical data or claiming clinical accuracy.

