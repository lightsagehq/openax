You didn't say which provider you use, so here are the options by platform. The common idea is to stop paying for compute while nobody is using the database. Storage keeps billing either way, but it's usually the small part of the cost.

## Pick the approach

**1. Scale to zero (best if your engine supports it, and no scheduler needed)**
- **Aurora Serverless v2:** Set the minimum capacity to 0 ACUs. The instance pauses after a period with no user-initiated connections, and you aren't billed for instance capacity while it's paused. It resumes on the next connection.
  - It needs a recent engine version: Aurora PostgreSQL 13.15+, 14.12+, 15.7+ or 16.3+, or Aurora MySQL 3.08+.
  - Open connections block the pause. Connection pools, monitoring agents and health checks can all keep it awake, so check those.
  - It also wakes for maintenance windows and failovers.
  - It resumes on the first connection, so expect a short delay on Monday morning.
- **Azure SQL Database serverless:** Enable auto-pause. The minimum delay is 15 minutes. Compute isn't billed while paused, but storage is.
  - It's General Purpose tier only.
  - Open sessions are the most common reason it doesn't pause.
  - Disabling auto-pause, or setting a high minimum compute, raises your cost.

**2. Scheduled stop/start (for provisioned instances)**
- **Aurora:** You stop the whole cluster, not individual instances. AWS automatically restarts a stopped cluster after 7 days. That's fine for a weekend stop, but a stop that lasts longer than a week needs automation to stop it again.
- Run the stop on Friday evening and the start on Monday morning. Use EventBridge Scheduler or a Lambda on AWS, or the equivalent scheduler on your platform.
- I didn't find sourced details for standard (non-Aurora) RDS or for Google Cloud SQL in my searches. Both support stopping an instance, but check the current docs for limits and for what still bills while stopped, such as storage and reserved IPs.

**3. Snapshot and delete (the most savings, the most work)**
- Take a snapshot Friday night, delete the instance, and restore it Monday. You only pay for snapshot storage, but restores can take a while for large databases. It's only worth it if staging is big and the restore time is acceptable.

## Practical tips
- Tag or schedule the stop and start as code (Terraform, CDK or similar), so it doesn't depend on someone remembering.
- The stopped database also affects anything that connects to it. Make sure the staging app, CI jobs and cron tasks can handle it being down or slow to wake.
- Weekdays only is roughly 5 of 7 days, so a weekend stop alone saves about 28% of compute. If you also stop it overnight, you could cut compute by around 65%.
- Reserved instances or savings plans cut the savings from stopping. Check you aren't committed to 24/7 usage you don't need.

If you tell me your provider and engine (for example RDS Postgres or Cloud SQL MySQL), I can write the exact schedule or Terraform for it.

Sources:
- [Scaling to Zero ACUs with automatic pause and resume for Aurora Serverless v2](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html)
- [Stopping and starting an Amazon Aurora DB cluster](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-cluster-stop-start.html)
- [Amazon Aurora Serverless v2 supports scaling to zero capacity](https://aws.amazon.com/about-aws/whats-new/2024/11/amazon-aurora-serverless-v2-supports-scaling-zero-capacity)
- [Serverless compute tier for Azure SQL Database](https://learn.microsoft.com/en-us/azure/azure-sql/database/serverless-tier-overview?view=azuresql)
- [Serverless tier billing (Azure)](https://docs.azure.cn/en-us/azure-sql/database/serverless-tier-billing?view=azuresql)
- [Reduce costs by lowering the auto-pause delay for serverless](https://techcommunity.microsoft.com/t5/azure-sql-blog/reduce-costs-by-lowering-the-auto-pause-delay-for-serverless/ba-p/4244978)