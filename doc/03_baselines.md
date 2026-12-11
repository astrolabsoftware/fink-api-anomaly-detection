# Baselines for Fink API Anomaly Detection and Forecasting

**Here (in Section 1) we detail Statistical baselines for anomaly detection problem, and further down (in Section 2), we will detail baselines for the outage forecasting problem.**

---
# 1. Statistical baselines for anomaly detection

## 1.1 Objective

We define 4 baseline methods to evaluate future anomaly detectors on Nginx logs. We will try to implement all these baselines with dedicated code. Each baseline is simple, reproducible, and independent of the detection model that will be studied later (whether or not it outperforms these baselines). The objective is therefore to measure whether a more elaborate method detects unusual behavior better than explainable statistical references. In the absence of incident/anomaly labels, the results describe the ability to detect atypical observations/outliers. The different baselines are:

| Baseline | Method | Type |
| --- | --- | --- |
| B1 | Operational rules and thresholds | Univariate, explicit rules |
| B2 | Classical Z-score | Univariate, parametric |
| B3 | Robust Z-score based on the median and MAD | Univariate, robust |
| B4 | Conditional temporal reference | Univariate, temporal context |

## 1.2. Baseline conventions

### 1.2.1 Input

Each baseline receives a temporal feature table built by the `03_feature_engineering.ipynb` pipeline.

Expected format: a `pandas.DataFrame` containing:

- a unique `timestamp` column, ordered chronologically;
- the numeric feature columns used by the method;

### 1.2.2 Output

Each baseline returns a table aligned with the input timestamps:

| Column | Type | Meaning |
| --- | --- | --- |
| `timestamp` | datetime | Window being analyzed |
| `anomaly_score` | float | The higher the score, the more atypical the window |
| `is_anomaly` | bool | Decision after applying the threshold |

### 1.2.3 Fitting and scoring

Methods that learn a reference follow this conceptual contract:

- `fit(reference_df)`: estimates parameters on the reference period;
- `score(data_df)`: calculates scores for a period to be evaluated;
- `predict(data_df, threshold)`: converts scores into decisions.

The reference period and the evaluation period must not overlap in the main experiment. Parameters learned on the reference remain fixed during evaluation, unless a separate experiment explicitly studies online adaptation.

## 1.3. Available features

The 23 current (+ Timestamps) features are grouped as follows:

- **Traffic:** `request_count`, `get_count`, `post_count`
- **HTTP reliability:** `http_4xx_count`, `http_5xx_count`, `http_4xx_rate`, `http_5xx_rate`
- **Clients:** `unique_client_count`
- **Volume:** `bytes_sent_sum`
- **Geography:** `unique_country_count`, `top_country_share`, `top_country_share_without_france`
- **Nginx errors:** `nginx_error_count`, `nginx_critical_count`, `nginx_timeout_count`, `nginx_connection_reset_count`, `nginx_broken_pipe_count`
- **Endpoints:** `endpoint_api_count`, `endpoint_unrecognized_count`, `unique_endpoint_count`
- **Temporal deltas:** `request_count_delta`, `http_5xx_rate_delta`, `nginx_error_count_delta`

The notebook (03) provides five feature subsets: `baseline` (9 features), `baseline_nginx` (14), `baseline_nginx_geography` (17), `baseline_nginx_geography_endpoints` (20), and `all` (23). B1-B4 use only the features relevant to them.

## 1.4. Baselines

### B1 - Operational rules and thresholds

**Principle.** Trigger an alert when at least one explicit rule is satisfied: high 5xx rate, abnormally high or low volume, high timeouts, nonzero critical errors, or high total number of Nginx errors.

The rules are combined with a logical OR:

$$
is\_anomaly_t = \bigvee_j \mathbb{1}[\text{rule}_j(X_t)]
$$

The shared score can be the maximum of the normalized scores for each rule or the number of triggered rules.

The implementation uses explicitly configured limits: maximum `http_5xx_rate`, minimum and maximum `request_count`, maximum `nginx_timeout_count`, and maximum `nginx_error_count`. Any nonzero `nginx_critical_count` triggers its own rule. Limits are exceeded strictly; a request count strictly below its minimum triggers the low-volume rule. The anomaly score is the number of triggered rules, and an observation is anomalous when that score is greater than zero. Configure and validate these limits before the evaluation period; the baseline does not learn or tune them on the data being scored.

**Limitations:** interpretable, but does not capture complex interactions well. Fixed thresholds can trigger during normal variations.

### B2 - Classical Z-score

**Principle.** Measure the deviation of a feature from its reference mean:

$$
z_t = \frac{x_t-\mu}{\sigma}, \qquad S_t=|z_t|
$$

where $\mu$ and $\sigma$ are estimated on the reference period. An initial two-sided threshold of `3` ($z_t>3$) can be tested, without considering it a guarantee of the false alert rate.

**Features to test:** test `request_count`, `http_5xx_count`, `http_5xx_rate`, and `nginx_error_count` separately.

**Edge case:** if `std` is zero or non-finite, for example, flag values that differ from the constant or declare the feature unusable. Do not silently produce infinite values.

**Limitations:** sensitive to extreme values in the reference; the mean and standard deviation may be unsuitable for asymmetric distributions.

### B3 - Robust Z-score (median and MAD)

**Principle.** Replace the mean and standard deviation with the median and the median absolute deviation (*Median Absolute Deviation*, MAD):

$$
m = \mathrm{median}(x), \quad MAD = \mathrm{median}(|x-m|)
$$

$$
z_t^{robuste} = \frac{0.6745(x_t-m)}{MAD}, \qquad S_t=|z_t^{robuste}|
$$

An initial threshold of `3.5` can be tested and then calibrated.

**Features:** the same univariate features as B2, to isolate the effect of the robust calculation.

**Edge case:** if the MAD is zero, for example, assign a zero score to values equal to the median and a high score to different values; keep the same rule in all experiments.

**Limitations:** does not correct for seasonality or temporal drift; discrete features can have a zero MAD.

### B4 - Conditional temporal reference

**Principle.** Compare an observation with the history of a comparable context rather than with a global mean. The context $C_t$ can represent the time slot or day of the week.

For the reference group $G(C_t)$, calculate a center $m(C_t)$ and a robust dispersion:

$$
S_t = \frac{|x_t-m(C_t)|}{1.4826\,MAD(C_t)}
$$

The factor `1.4826` converts the MAD into a robust estimate of the standard deviation under a normality assumption. If the dispersion is zero, apply the policy defined for B3.

**Comparison window:** with 5-minute windows, start with wider time slots, for example 30 or 60 minutes.

**Calibration:** learn parameters and thresholds on the reference only; an evaluated observation must not contribute to its own reference.

**Limitations:** depends on the amount of historical data and may handle special days poorly, such as lasting changes in traffic.

## 1.5. Evaluation protocol (unsupervised learning)

### 1.5.1 Temporal split

1. Split the reference (train) and evaluation (test) chronologically (temporally); do not randomly shuffle the windows.
2. Fit parameters on the reference only. Do not use the evaluation set to calculate means, medians, covariances, expected rates, or thresholds (avoid leakage).

### 1.5.2 Metrics to report

Without incident labels, precision, recall, or F1 cannot be presented as available metrics. At minimum, report:

- **Number and rate of alerted windows.**
- **Number of alert sequences**, with a predefined grouping rule.
- **Sequence duration**, total and median.
- **Temporal concentration**, by day and period.
- **Signal consistency**, with the features that explain the alerts.
- **Stability**, variation in scores and alert rate between reference periods.
- **Computational cost**, if relevant.


### 1.5.3 Evaluation with synthetic perturbations

Create copies of the windows and apply controlled perturbations without modifying the original data. Possible scenarios:

- spike or drop in `request_count`;
- increase in `http_5xx_count` and the corresponding rate;
- increase in `nginx_timeout_count`;
- gradual drift over several windows;
- combined anomaly through moderate variations in several features.

The modified windows are known by construction. Report the proportion detected, the detection delay for sequential perturbations, and alerts outside the perturbed windows, by type and intensity.

Preserve the constraints between features as much as possible: `http_5xx_count` must not exceed `request_count`,….

### 1.5.4 Interpretation

Without labels, the number of detected anomaly windows, response to synthetic perturbations, persistence of alerts, stability, and cost can be compared. These measures alone cannot support the conclusion that a method detects real incidents better. Later validation using known incidents, operational logs, or human review is necessary.


---

# 2. Baselines for Outage Forecasting

## 2.1. Objective

Before evaluating more complex Machine Learning and Deep Learning models, simple forecasting benchmarks must be established. These baselines provide reference performance levels to determine whether more sophisticated models actually improve forecasting accuracy. Any Machine Learning model considered for deployment should demonstrate better performance than these baseline approaches on the validation and test datasets.

## 2.2. Baseline conventions

### 2.2.1. Input

Baselines use the information available at the reference time \(t\). The input consists of three metrics:

- `anomaly_score`
- `cpu_rate`
- `ram_rate`

For each metric, 4 observations are available:

- Current value at \(t\).
- Previous value at \(t-5\).
- Previous value at \(t-10\).
- Previous value at \(t-15\).

The input therefore covers the last 15 minutes of observations, including the current measurement.

### 2.2.2. Output

baselines generate forecasts for the 3  metrics at 3 future horizons:

- \(t+5\) minutes.
- \(t+10\) minutes.
- \(t+15\) minutes.

Each forecast produces 9 predicted values:

| Horizon | Predicted variables |
|---|---|
| +5 min | anomaly_score, cpu_rate, ram_rate |
| +10 min | anomaly_score, cpu_rate, ram_rate |
| +15 min | anomaly_score, cpu_rate, ram_rate |

**Important:** baselines generate the same predicted value for a given metric across all 3 forecasting horizons. However, the prediction errors are evaluated separately at each horizon because the actual future (ground-truth) observations may differ.

### 2.2.3. Fitting and prediction

These baselines are deterministic forecasting methods. They do not require model fitting, parameter optimization or a training phase. Predictions are computed directly from the historical observations available at time \(t\). Both methods use the same input observations, prediction horizons and evaluation timestamps to ensure a fair comparison with Machine Learning models.

---

## 2.3. Baselines

### 2.3.1. B1 - Persistence (Naive Forecasting)

The persistence baseline assumes that the metrics will remain unchanged over the forecasting period. The latest available observation at time \(t\) is used as the prediction for all future horizons. Mathematically:

$$
\hat{y}_{t+h}=y_t
$$

where:

- $y_t$ represents the observed value at time $t$.
- $\hat{y}_{t+h}$ represents the predicted value at horizon $h$.
- $h \in \{5,10,15\}$ minutes.

The same assumption is independently applied to `anomaly_score`, `cpu_rate` and `ram_rate`.

**Example**

If the current measurements are:

| Metric | Value at t | +5 min | +10 min | +15 min |
|---|---:|---:|---:|---:|
| anomaly_score | 0.10 | 0.10 | 0.10 | 0.10 |
| cpu_rate | 0.15 | 0.15 | 0.15 | 0.15 |
| ram_rate | 0.75 | 0.75 | 0.75 | 0.75 |

**Rationale**

Persistence is a fundamental reference for short-term forecasting, particularly when monitored metrics exhibit temporal stability. A more sophisticated forecasting model should outperform this baseline to demonstrate that it provides additional predictive value.

### 2.3.2. B2 - Moving Average

The moving average baseline predicts future metric values using the arithmetic mean of the 4 most recent observations, including the current observation at time \(t\). It smooths short-term fluctuations and provides a more stable forecast than persistence.

For each  metric:


$\hat{y}_{t+h} = \frac{y_t + y_{t-5} + y_{t-10} + y_{t-15}}{4}, \quad h \in \{5,10,15\}$

where:

- $y_t$ is the current observation.
- $y_{t-5}$, $y_{t-10}$ and $y_{t-15}$ are historical observations.
- $h \in \{5,10,15\}$ minutes.
The resulting average is used as the prediction for all three future horizons.

**Example**

Suppose the four most recent CPU measurements are:

| Timestamp | CPU |
|---|---:|
| t-15 min | 0.10 |
| t-10 min | 0.12 |
| t-5 min | 0.14 |
| t | 0.18 |

The moving average is:

$\widehat{CPU} = \frac{0.10+0.12+0.14+0.18}{4} = 0.135$

Therefore:

| Metric | +5 min | +10 min | +15 min |
|---|---:|---:|---:|
| CPU pred | 0.135 | 0.135 | 0.135 |

The same calculation is independently performed for `anomaly_score` and `ram_rate`.

**Rationale**

The moving average reduces the influence of short-lived fluctuations and provides a simple reference for metrics that evolve relatively smoothly over time. It is particularly relevant for CPU and RAM utilization, where short-term variations may not necessarily indicate a sustained change in resource consumption.

---

## 2.4. Evaluation protocol

### 2.4.1. Evaluation strategy

Since baselines are deterministic forecasting methods that do not require model fitting, they can be evaluated directly on the entire dataset. Their performance is computed over all eligible observations to establish overall reference performance.

For a fair comparison with Machine Learning models, baseline predictions are also evaluated separately on the validation and test periods, using the same chronological split and evaluation timestamps.

**Chronologicall split (Time based split):** For Machine Learning experiments, for example the dataset can chronologically be divided   into:

- Training set: 80%.
- Test set: 20%.


A 15-minute gap (three observations at a 5-minute sampling frequency) is maintained between consecutive partitions to prevent future target values from crossing partition boundaries.

**Important:** The training set is not required to evaluate these baselines. Its performance can nevertheless be reported for descriptive purposes.

### 2.4.2. Evaluation metrics

The primary evaluation metric (for baselines et candidates models) is **Mean Absolute Error (MAE)**. MAE measures the average absolute difference between predicted and observed values:

$$
MAE =
\frac{1}{N}
\sum_{i=1}^{N}
|y_i-\hat{y}_i|
$$

where:

- $y_i$ is the observed value (the true value).
- $\hat{y}_i$ is the predicted value.
- $N$ is the number of evaluated observations.

MAE is initially selected because it is easy to interpret and expresses the average forecasting error in the original scale of each metric. Although both baselines generate the same predicted value for a given metric across all three forecasting horizons, their errors are evaluated separately at +5, +10 and +15 minutes. This distinction is important because actual future values may evolve differently over time, resulting in different forecasting errors for each horizon.

Performance is therefore reported separately for each monitored metric and forecasting horizon.


**Example (metric : cpu):** The same evaluation is performed for `anomaly_score` and `ram_rate`: 

| Baseline | Eval period | Horizon | Metric | MAE |
|---|---|---|---|---:|
| Persistence | Train| +5 min | CPU | ... |
| Persistence | Train | +10 min | CPU | ... |
| Persistence | Train | +15 min | CPU | ... |
| Moving Average | Train | +5 min | CPU | ... |
| Moving Average | Train | +10 min | CPU | ... |
| Moving Average | Train | +15 min | CPU | ... |
| Persistence | Test | +5 min | CPU | ... |
| Persistence | Test | +10 min | CPU | ... |
| Persistence | Test | +15 min | CPU | ... |
| Moving Average | Test | +5 min | CPU | ... |
| Moving Average | Test | +10 min | CPU | ... |
| Moving Average | Test | +15 min | CPU | ... |

**Note:** The baselines are evaluated separately on the Train and Test periods to ensure a fair comparison with future Machine Learning models, which will follow the same data split. However, since these baselines are deterministic methods that do not require any training or parameter fitting, their evaluation could technically be performed on the entire dataset (Train + Test). The Train/Test separation is therefore maintained solely for consistency in the comparison.

**Additional consideration – Anomaly Score**

Since anomaly scores are expected to remain close to 0 for most observations, MAE alone may not adequately capture a model ability to anticipate anomaly peaks. Therefore, additional evaluation metrics should be considered:

- **Anomaly event recall:** measures the proportion of actual anomaly events correctly predicted by the model.
- **False alarm rate:** measures the proportion of predicted anomaly events that do not correspond to actual anomalies (i.e., the predicted `anomaly_score` > 0, while the actual `anomaly_score` = 0).

These metrics provide a better understanding of the model's ability to anticipate anomalies while limiting false alarms.

### 2.4.3. Comparison with Machine Learning models

The baselines serve as reference benchmarks for evaluating more sophisticated forecasting approaches.

Machine Learning models are trained on the training set, evaluated on the independent test set.

For a fair comparison:

- The same input features must be used.
- The same forecasting horizons must be considered.
- The same evaluation timestamps must be retained.
- MAE must be calculated separately for each metric and horizon.

A Machine Learning model is considered useful when it consistently improves upon the baseline performance, particularly on the test periods.


---


## References

- NIST/SEMATECH, *e-Handbook of Statistical Methods*, “Detection of Outliers”: https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm
