# EarthScape integration setup

EarthScape runs in local mode without external infrastructure. Configure one or more
integrations through environment variables; secrets must not be committed.

## HDFS (WebHDFS)

Set `HDFS_WEBHDFS_URL`, for example `http://namenode:9870/webhdfs/v1`.
Set `HDFS_USER` when the cluster is not using a stronger identity mechanism.
The app exposes configuration and probe status; it does not claim HDFS operations
are live unless the configured endpoint responds.

## Hadoop YARN

Set `YARN_RESOURCE_MANAGER_URL`, for example `http://resource-manager:8088`.
Set `HADOOP_USER` when required. Kerberos or an authenticated proxy should be
implemented with the cluster's supported client and credential mechanism.

## Kafka

Set `KAFKA_BOOTSTRAP_SERVERS`, optional SASL values, and `KAFKA_TOPIC`.
No consumer or producer is started until the environment is explicitly configured.

## MongoDB

Set `MONGODB_URI` and `MONGODB_DATABASE`. For MongoDB, use separate collections:

- `climate_readings`: high-write station observations; index by station/date
- `alerts`: incident records; index by descending time
- `tickets`: support records; unique Ticket ID index
- `users`: authentication records; unique username index

MongoDB's native time-series collection is appropriate for high-frequency
`climate_readings` if the deployment and driver version support it. In that case,
use `timestampField: "Date"`, `metaField: "Station"`, and a suitable granularity.

## Deployment

Copy `.env.example` to `.env`, fill non-secret addresses and secret variable names,
and provide secrets through the deployment platform or environment. Docker Compose:

```powershell
docker compose up --build
```
