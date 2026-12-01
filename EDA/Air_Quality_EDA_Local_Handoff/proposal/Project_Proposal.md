# Project Proposal: Fusing Air Quality Data Across the Punjab–Delhi Airshed

Source: https://docs.google.com/document/d/1lVnfisWPf9uIIsql51IATS9a0B06SWhlaJIoArrYaQA/edit

Read on 30 November 2026. The content below preserves the current proposal's substantive text in Markdown, with its tables reformatted.

## Abstract

This project aims to combine air quality readings from India and Pakistan with weather and fire data to forecast PM2.5 across the Punjab airshed. The goal is to test whether combining these different sources through different model architectures improve forecasts, especially during smog spikes, and whether the model can make useful predictions across the border. The final output will be a comparison of forecasting models and an estimate of how external activity affects predicted pollution.

## Project plan

| Item | Description |
|---|---|
| Research question | Does a model using changing wind patterns and fire locations forecast smog better than simpler models? How well does it perform across the border? |
| Forecast periods | 24, 48, and 72 hours ahead |
| Expected outcomes | Model comparison, forecast results for the Punjab airshed, and an estimate of the effect of fire data |

## Datasets

| Dataset | Use |
|---|---|
| CPCB air quality data, India | PM2.5 readings from Indian monitoring stations |
| India Open Government Data Platform | Additional hourly readings from Indian stations |
| OpenAQ | Search and combine station readings from both countries |
| PAQI data, Pakistan | Historical PM2.5 readings from Pakistani sensors |
| Hawanama | Hourly community monitor readings across India and Pakistan |
| ERA5 | Wind, boundary-layer height, and other weather features |
| MERRA-2 | Alternative weather data and possible aerosol features |
| NASA FIRMS | Satellite fire detections as potential crop-burning sources |
| CAMS | Optional modeled air pollution data for regional context |

Limitation: Pakistani station readings were limited and less consistent so usable station coverage and historical records will be checked before modeling.

## Method and evaluation

| Stage | Plan |
|---|---|
| Prepare and fuse data | Align hourly pollution readings with station locations, weather conditions, and nearby fire detections. |
| Starting baselines | Compare with persistence, a GRU model without station graphs, and a distance-based graph model. |
| Model comparison | Test GRU, STGCN, GAT-GRU, and Neural CDE + GAT where time and data allow. In addition to this compare the no-graph, distance, fixed-wind, and switching wind/calm graphs. |
| Ablations | Remove fire data; remove weather features; replace the switching graph with a fixed graph; and hide stations to test missing-data robustness. |
| Evaluation | Report MAE and RMSE for 24-, 48-, and 72-hour forecasts. Compare performance during smog spikes and calm versus windy periods. |
| Cross-border test | Train mainly on Indian stations and evaluate on Pakistani stations, including Lahore, where sufficient data are available. Also compare with results when Pakistani readings are included in training. |

## Expected outcomes and timeline

| Project period | Planned work |
|---|---|
| PHASE1 | Check data coverage and select usable stations |
| PHASE2 | Combine and prepare pollution, weather, and external fire data |
| PHASE3 | Train baseline and graph models, run ablation tests and finalise hyperparameters for final forecast |
| PHASE4 | Evaluate forecasts and test the cross-border performance |
| PHASE5 | Complete the report, present results and questioning |

The final deliverables will be a forecast model comparison and a report describing how well the fused data predicts PM2.5 across Punjab, including its performance during smog spikes and the contribution of fire data.
