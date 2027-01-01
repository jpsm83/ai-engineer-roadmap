# AWS Explained: The Most Important AWS Services To Know — Study Reference

Study notes for Be A Better Dev's *AWS Explained: The Most Important AWS Services To Know* (YouTube), plus current AWS facts and an interview map from tools that do the same jobs.
**Regions and request path → DNS, storage, CDN → APIs and edge security → compute → data and cache → events → analytics → logs → CI/CD and IaC → identity and network → similar tools you already used → interview depth: design choices, failure modes, and security defaults.**

---

## How to use this file

AWS has 300+ services. You need about 50 names, and a smaller set you can explain without notes.

For a fullstack interview, learn these six first: **S3, CloudFront, EC2, RDS, API Gateway, Lambda**. Then add IAM, VPC, CloudWatch, and Route 53. The rest of this file is the map around those names.

Say this if AWS comes up and you have not run it in production:

> I have not owned an AWS account as my daily job. I know what each service is for, and I have already shipped the same jobs with other tools: Cloudinary and Vercel for media and delivery, PostgreSQL and MongoDB Atlas for data, Auth0 and NextAuth for login, Docker for containers, GitHub for CI. I would ramp on the team's real AWS setup in the first weeks.

---

## Part 1 — Cloud basics the video assumes

### Regions and Availability Zones

An **AWS Region** is a geographic area, for example `eu-west-1` (Ireland). An **Availability Zone (AZ)** is one or more isolated data centers inside that Region. Production apps put compute and databases in more than one AZ so one data-center failure does not take the product down.

You pick a Region when you create most resources. Put the app close to the users, and keep related services in the same Region unless you have a reason to split them.

### Shared responsibility

AWS runs the data centers, hardware, and the managed service. You own what you put on it: IAM permissions, bucket privacy, app code, secrets, patches on EC2, and data you store.

### The usual request path

```mermaid
flowchart LR
  User[Browser] --> DNS[Route 53]
  DNS --> Edge[CloudFront plus WAF]
  Edge --> Static[S3 static files]
  Edge --> API[API Gateway or load balancer]
  API --> Compute[Lambda ECS or EC2]
  Compute --> DB[(RDS DynamoDB or cache)]
  Compute --> Files[S3 uploads]
```

A user types a domain. DNS sends them to CloudFront or a load balancer. Static files come from S3. API calls hit compute. Compute reads and writes a database and may store files in S3.

---

## Part 2 — DNS, files, and CDN

### Amazon Route 53

**Route 53** is AWS DNS and traffic routing. It maps `example.com` to a CloudFront distribution, a load balancer, or another endpoint.

It can also:

- Run **health checks** and send traffic only to healthy targets.
- Use **geolocation** routing to send users to the nearest Region.
- Use **latency** routing to send users to the fastest endpoint.
- Use **failover** so a backup endpoint takes traffic when the primary fails.

Point DNS at CloudFront or a load balancer. Do not point a public domain straight at one EC2 instance.

Similar job you already know: a domain registrar plus Vercel domain settings. You attach a domain, Vercel or the host serves the site.

### Amazon S3

**Amazon S3** is **object storage**. You store files as objects in a **bucket**. Each object has a key, for example `media/hero.jpg`. S3 is for files, backups, static sites, logs, and data lakes. It is not a disk you mount, and it is not a relational database.

Facts that change how you use it:

- Buckets and objects are **private by default**. **Block Public Access** is on by default. Keep it on unless you have a specific public-read case.
- An upload can **trigger** Lambda, SQS, or EventBridge. That is how you resize an image or scan a file after it lands.
- Storage classes move cold data to cheaper tiers. Lifecycle rules do that automatically.
- A bucket lives in a Region. Global users feel latency unless CloudFront sits in front.

**Presigned URLs** let a browser upload or download one object for a short time without making the bucket public. That is the usual pattern for user media.

Similar job you already used: **Cloudinary**. You uploaded images, Cloudinary stored them, transformed them, and served them on a CDN URL. On AWS that job splits: S3 stores the file, CloudFront delivers it, Lambda can transform it after upload.

### Amazon CloudFront

**CloudFront** is AWS's **CDN**. It caches content at **edge locations** close to the user. The origin can be an S3 bucket, a load balancer, API Gateway, or any HTTP server.

If the edge already has the file, CloudFront returns it. If not, it fetches from the origin and caches it. Use it for HTML, CSS, JS, images, and also for APIs when you want TLS, caching, and WAF at the edge.

Keep private editorial or user data off a public cache. Cache public assets. Use signed URLs or signed cookies for private files.

Similar job you already used: **Cloudinary delivery URLs** and **Vercel**. Both put the site or media close to the visitor so the origin is not hit on every request.

```mermaid
flowchart LR
  UserEU[User in Spain] --> EdgeEU[CloudFront edge]
  UserUS[User in US] --> EdgeUS[CloudFront edge]
  EdgeEU --> Origin[S3 or app origin in one Region]
  EdgeUS --> Origin
```

---

## Part 3 — APIs and edge security

### Elastic Load Balancing

A **load balancer** is one public entry that spreads requests across many healthy targets: EC2 instances, containers, or IPs, often in several AZs.

Use an **Application Load Balancer (ALB)** for HTTP and HTTPS. It can route by path or host, terminate TLS with a certificate from ACM, and work with Auto Scaling. Current generation also includes Network Load Balancer and Gateway Load Balancer. Classic Load Balancer is the old generation.

**Sticky sessions** keep one user on the same target. Use them only when the app stores session state on that machine. Prefer stateless Node services and shared session storage.

Similar job: Nginx or a platform router in front of several Node processes. Vercel hides this. You still need the idea: many instances, one URL, health checks.

### Amazon API Gateway

**API Gateway** is a managed API front door. It exposes REST, HTTP, or WebSocket APIs and forwards to Lambda, HTTP backends, or some AWS services directly.

It gives you throttling, API keys, request validation, auth checks, and usage plans. Use it when the API is serverless or you want AWS to own the public HTTP layer. Use a load balancer when you already run a fleet of containers or VMs that speak HTTP themselves.

Similar job: Express routes on Node, or Next.js route handlers. You already designed endpoints, status codes, and auth checks. API Gateway is that front door as a managed AWS service.

### AWS WAF, Shield, and Certificate Manager

**AWS WAF** is a web application firewall. Attach it to CloudFront, an ALB, or API Gateway. Rules can block SQL injection patterns, bad bots, and chosen IPs.

**AWS Shield Standard** is free DDoS protection on Route 53, CloudFront, and load balancers. **Shield Advanced** is a paid add-on for mission-critical apps. It currently starts at **$3,000 per month** with a one-year commitment, plus usage fees. Small apps stay on Standard plus WAF.

**AWS Certificate Manager (ACM)** issues and renews TLS certificates for AWS endpoints so traffic is HTTPS. You can also import a certificate from another authority.

### Amazon Cognito

**Cognito** is managed user sign-up, sign-in, and tokens for your app. A **user pool** stores users. After login the app gets tokens. API Gateway or your backend checks the token before it runs the request.

**Authentication** is who the user is. **Authorization** is what they may do. Cognito groups and attributes can mark admin vs reader. Your API still enforces the rule on the server.

Similar job you already used: **Auth0**, **NextAuth**, and **Passport**. Same flow: login, token or session, protect the API.

---

## Part 4 — Compute

Compute is where business logic runs: validate input, talk to the database, call other APIs.

```mermaid
flowchart TD
  Need[Need to run code] --> Q1{Must you control the OS?}
  Q1 -->|Yes| EC2[EC2]
  Q1 -->|No| Q2{Is it a container?}
  Q2 -->|Yes| ECS[ECS with Fargate or EC2]
  Q2 -->|No| Q3{Short event or HTTP job?}
  Q3 -->|Yes| Lambda[Lambda]
  Q3 -->|No| ECS
```

### Amazon EC2

**EC2** rents virtual machines. You choose OS, size, and network. You patch the OS, watch disk and CPU, and stop instances you no longer need.

Use EC2 when you need a long-running process, a custom OS package, or full control. Pair it with an Auto Scaling group and a load balancer. One naked instance is a single point of failure.

Similar job: a Linux server or VPS running Node. You already know process, port, env vars, logs, and restarts. EC2 is that machine, rented from AWS.

### AWS Lightsail

**Lightsail** is a simplified VPS: templates for WordPress and similar apps, a smaller console, a higher price than raw EC2. Fine for a personal site. Weak fit for a serious API platform.

### Amazon ECS, Fargate, and EKS

**ECS** runs Docker containers and keeps the desired number of tasks healthy.

- **ECS on EC2:** you still manage the VMs under the containers.
- **Fargate:** you declare CPU, memory, and task count. AWS places the containers. You do not SSH into a host.

**EKS** is managed Kubernetes. Use it when the team already runs Kubernetes. EKS can also run Pods on Fargate.

Similar job you already used: **Docker**. You package the app and its runtime in an image. ECS is the AWS service that runs that image in production.

### AWS Lambda

**Lambda** runs code without you managing servers. You upload a function. AWS scales it with demand and bills for use.

The original model is an **event function**: API Gateway, S3, SQS, EventBridge, or Cognito invokes a handler. Lambda also offers **Web Functions** for Node HTTP servers, and **MicroVMs** for longer isolated sessions. For interviews, the event-function model is the one to explain.

Lambda fits webhooks, image jobs after an S3 upload, queue consumers, and small APIs. It is a poor fit for a process that must stay in memory for hours with local disk state.

Similar job: **Vercel serverless functions** and **Next.js API routes**. Request comes in, function runs, function ends. Same shape as Lambda behind API Gateway.

### EBS and EFS

**EBS** is a block disk attached to one EC2 instance, like a cloud SSD. Use it for the instance OS and for databases you run yourself.

**EFS** is a shared network file system. Several instances or containers can mount the same files.

S3 is objects over HTTP. EBS is a disk. EFS is a shared folder. Do not mix those three names.

---

## Part 5 — Secrets and config

**AWS Secrets Manager** stores credentials: database passwords, API keys, tokens. Values are encrypted. The app reads the secret by name at runtime. IAM decides who can read it. Secrets Manager can rotate supported secrets.

**Systems Manager Parameter Store** stores config: URLs, feature names, AMI IDs. Use Secrets Manager for credentials that need rotation. Parameter Store can also point at a Secrets Manager secret.

**AWS AppConfig** stores feature flags and runtime config. The app reads a flag and takes the new path or the old path without a redeploy. An agent can poll AppConfig so instances stay current.

Never put secrets in Git, in the frontend bundle, or in a public S3 object. Similar job: Vercel environment variables, and `.env` files that stay off Git.

---

## Part 6 — Databases and cache

Pick the store from the access pattern, not from the brand.

| Need | AWS service |
| --- | --- |
| SQL, joins, transactions | RDS or Aurora |
| Key-value, huge scale, simple access | DynamoDB |
| MongoDB-style documents | DocumentDB, or MongoDB Atlas |
| Cassandra-style wide rows | Keyspaces |
| Graph relationships | Neptune |
| Search and log analytics | OpenSearch |
| Hot reads in memory | ElastiCache or MemoryDB |

### Relational: RDS and Aurora

**Amazon RDS** runs managed MySQL, PostgreSQL, MariaDB, Oracle, and SQL Server. AWS handles backups, patching, and optional **Multi-AZ** standby.

**Amazon Aurora** is AWS's MySQL- and PostgreSQL-compatible engine, with a shared storage layer and optional **Aurora serverless**. Serverless scales capacity with load. With a minimum of 0 ACUs it can pause when idle and resume on the next connection. Use pause for dev or idle internal apps, not for a site that cannot wait on resume.

Similar job you already used: **PostgreSQL** and **MySQL**. RDS is that same database, hosted and backed up by AWS. Your SQL, indexes, and migrations still matter.

### NoSQL: DynamoDB, DocumentDB, Keyspaces

**DynamoDB** is a managed key-value and document store. You design the table around the queries. Lookups by key are fast and predictable. You do not manage servers.

**DocumentDB** is a managed document database compatible with MongoDB APIs. **Keyspaces** is managed Cassandra.

Similar job you already used: **MongoDB** and **MongoDB Atlas**. Atlas is the same idea as DocumentDB or RDS: you use the database, the vendor runs the servers.

### Graph, search, and migration

**Neptune** stores nodes and edges. Use it for "friends of friends" and other relationship queries.

**OpenSearch** is AWS's search and analytics engine, forked from Elasticsearch. Use it for full-text search, autocomplete, and log analytics. Dashboards play the Kibana role.

**DMS (Database Migration Service)** copies a database into AWS, for example on-prem PostgreSQL into RDS, including ongoing replication during cutover.

### Cache: ElastiCache and MemoryDB

A **cache** keeps hot data in memory so reads skip the database.

**ElastiCache** is a managed cache for **Valkey**, **Redis OSS**, and **Memcached**. It can be serverless or node-based. Treat a cache as disposable unless you turned durability on: if the cache is empty, the app reads the database and fills the cache again.

**MemoryDB** is a durable in-memory database compatible with Valkey and Redis OSS. Data is written to a Multi-AZ log, so a node failure does not wipe the dataset. Use MemoryDB when the in-memory store is the source of truth. Use ElastiCache when the database is the source of truth.

---

## Part 7 — AI services

**Amazon Bedrock** is the developer API for foundation models: chat, embeddings, image, and other hosted models. You call a model. You do not train it. Similar job: **OpenAI API** and **Anthropic API**.

**Amazon SageMaker** is the platform to build, train, deploy, and monitor your own models. Use Bedrock to consume models. Use SageMaker to own the training and hosting pipeline.

**Amazon Rekognition** labels images and video: objects, faces, text, scenes.

**Amazon Polly** turns text into speech.

**Amazon Transcribe** turns speech into text and can separate speakers.

Similar job: you already call hosted model APIs from Node or Python. Bedrock is that pattern inside AWS, with IAM instead of a vendor API key in many setups.

---

## Part 8 — Events and workflows

```mermaid
flowchart LR
  Producer[Order service] --> SNS[SNS topic]
  SNS --> SQS1[SQS fraud queue]
  SNS --> SQS2[SQS email queue]
  SQS1 --> Worker1[Lambda or ECS consumer]
  SQS2 --> Worker2[Lambda or ECS consumer]
```

### SNS and SQS

**SNS** is pub/sub. A publisher sends one message to a **topic**. SNS copies it to every subscriber: SQS, Lambda, HTTP, email, SMS.

**SQS** is a queue. Messages wait until a consumer pulls and deletes them. **Standard** queues are high throughput with best-effort order. **FIFO** queues keep order and reduce duplicates.

The common pattern is SNS plus SQS: one event fans out, each worker reads at its own speed. The API does not wait for email, fraud checks, and analytics.

Similar job: **n8n** workflows, and any background job you already ran after an HTTP request returned. Same idea: accept the request, do slow work later.

### EventBridge

**EventBridge** is an event bus. AWS services and your apps put events on the bus. Rules match event patterns and send them to Lambda, SQS, Step Functions, and other targets. EventBridge can see AWS events such as an EC2 state change. It also has a schema registry so consumers can see the event shape.

**EventBridge Scheduler** is the current tool for cron jobs and one-time future tasks. AWS recommends it over older EventBridge scheduled rules. Example: three hours after shipment, invoke Lambda to send "your order is on the way."

### Step Functions and MWAA

**Step Functions** runs a workflow as a state machine: steps in order, branches, parallel work, retries, and failure paths. Each step can call Lambda or another AWS API. Use it when one request starts a multi-step business process.

**Amazon MWAA** is managed Apache Airflow. Use it when the team already writes Airflow DAGs, often for data pipelines. Step Functions is the AWS-native choice for application workflows.

Similar job: **n8n**. You already chained steps, branches, and retries. Step Functions is that graph, hosted on AWS.

---

## Part 9 — Analytics and streaming

Raw files land in **S3**. Then you query or transform them.

**Athena** runs SQL on files in S3. You do not load a warehouse first. Pay for the data scanned. Good for ad-hoc questions on logs and exports.

**Glue** is serverless ETL: crawl schemas, clean data, write results back to S3 or a warehouse.

**EMR** runs Spark, Hadoop, and similar cluster jobs when you need heavy custom processing.

**Redshift** is a columnar data warehouse for large analytical queries and many BI users. It is expensive. Use Athena or a smaller store until the workload is truly warehouse-sized.

**QuickSight** is BI dashboards, similar to Power BI. It can read Redshift, Athena, and other sources.

**Kinesis Data Streams** ingests a live stream: clicks, IoT readings, orders. Consumers read the stream in near real time.

**Amazon Data Firehose** (older name: Kinesis Data Firehose) buffers a stream and delivers it to S3, Redshift, OpenSearch, and other destinations. Use Streams when you process records as they arrive. Use Firehose when you only need to land the data.

Similar job: ThingWorx already showed you live machine data, then screens and history on top. Kinesis is the AWS pipe for that kind of high-volume event flow.

---

## Part 10 — Logs, metrics, and audit

**CloudWatch** is the default monitor. Send app logs to **CloudWatch Logs**, query them with **Logs Insights**, chart **metrics**, put charts on **dashboards**, and fire **alarms** when a metric crosses a threshold. Alarms can notify SNS or scale a service.

**CloudTrail** records AWS API calls: who created a bucket, who changed IAM, who stopped an instance. Use it for audit, not for `console.log` from Node.

**AWS Config** checks resource rules over time, for example "every bucket must block public access," and flags drift.

**X-Ray** stores traces of a request across services. The X-Ray SDKs and daemon are in maintenance. For new apps, instrument with **OpenTelemetry** and send traces to X-Ray or **CloudWatch Application Signals**.

Similar job: Vercel logs, browser DevTools, Postman, and **LangSmith** or **Phoenix** traces. Same questions: what failed, how slow, which hop.

---

## Part 11 — CI/CD, infrastructure as code, and helpers

### CodeBuild, CodeDeploy, CodePipeline

**CodeBuild** compiles and tests. **CodeDeploy** rolls a build onto EC2, Lambda, or ECS. **CodePipeline** chains source, build, test, and deploy across environments.

Similar job you already used: **Git** and **GitHub**. GitHub Actions is the same pipeline idea: on pull request, install, test, build; on main, deploy.

### CloudFormation and CDK

Clicking in the console does not repeat cleanly in a second Region. **Infrastructure as code** writes the desired resources in files and lets AWS create them.

**CloudFormation** uses YAML or JSON templates. **AWS CDK** defines the same resources in TypeScript, Python, and other languages, then synthesizes CloudFormation. CDK is easier to reuse. CloudFormation is still the engine underneath.

### Amplify, AppSync, WorkSpaces, assistants, MCP

**Amplify** scaffolds a web app: hosting, auth, APIs. Fast for a prototype. Teams often outgrow it and manage S3, Cognito, and APIs themselves.

**AppSync** is managed GraphQL. You define a schema and resolvers. AppSync talks to DynamoDB, Lambda, RDS, and other sources, and supports subscriptions.

**WorkSpaces** is a cloud desktop for end users, not a web hosting service.

The video's **Amazon Q** name is now split. Console chat is the **AWS assistant**. IDE help is **Amazon Q Developer**, with **Kiro** as the current CLI and the path AWS is moving IDE plugins toward.

**AWS MCP Server** lets an AI agent search AWS docs and, with your IAM credentials, call AWS APIs. Treat it like production access: least privilege, no admin keys in the agent, CloudTrail on.

---

## Part 12 — Identity and network

### IAM and Identity Center

**IAM** controls who can call AWS APIs.

- An **IAM user** is a long-lived identity. Prefer not to use users for apps.
- A **role** is a set of permissions that a person, an EC2 instance, a Lambda function, or another account can **assume**. The runtime gets temporary credentials.
- A **policy** is a JSON document of Allow or Deny on actions and resources.

Give a Lambda role only the S3 prefix and table it needs. Do not attach admin to an app. Do not use the account root user for daily work.

**IAM Identity Center** connects company login, for example Okta or Google Workspace, to AWS accounts and roles. People sign in once and get short-lived access.

Similar job: Auth0 roles, and never putting admin keys in the frontend.

### VPC, VPN, PrivateLink

A **VPC** is your private network in a Region. **Subnets** live in one AZ. Public subnets route to an internet gateway. Private subnets hold databases and app servers that should not have a public IP.

A **security group** is a stateful firewall on a resource. A database security group should allow traffic from the app, not from `0.0.0.0/0`.

**Site-to-Site VPN** or **Client VPN** connects an office or laptop to the VPC. **PrivateLink** and **VPC endpoints** let private resources call AWS APIs without sending that traffic over the public internet. **VPC peering** or a transit gateway connects two VPCs.

```mermaid
flowchart TB
  Internet[Internet] --> IGW[Internet gateway]
  IGW --> Public[Public subnet: load balancer]
  Public --> Private[Private subnet: app]
  Private --> Data[Private subnet: RDS]
  Private --> Endpoint[VPC endpoint to S3]
```

---

## Part 13 — Interview map: AWS vs tools you already used

Use this table out loud. Name the AWS service, the job, then the tool you actually used.

| AWS | Job | Similar tool you used | What to say |
| --- | --- | --- | --- |
| S3 | Store files and media | Cloudinary | I uploaded images to Cloudinary and served them by URL. S3 is the AWS object store for that job. |
| CloudFront | CDN close to the user | Cloudinary CDN, Vercel | Cloudinary and Vercel already cached and delivered assets near the visitor. CloudFront is the AWS CDN. |
| Route 53 | Domain to app | Vercel domains, registrar DNS | I already attach a domain to a host. Route 53 is AWS DNS plus health and failover routing. |
| Lambda | Run code per request or event | Vercel functions, Next.js API routes | Same shape: request in, function runs, no server for me to patch. |
| API Gateway | Public API front door | Express, Next.js routes | I already designed REST endpoints, auth, and status codes. API Gateway is that layer managed by AWS. |
| EC2 | Virtual machine | Linux host for Node | Same ops ideas: process, port, env, logs, restart. |
| ECS / Fargate | Run containers | Docker | I package the app as an image. ECS runs that image and keeps tasks healthy. |
| RDS / Aurora | Managed SQL | PostgreSQL, MySQL | Same SQL and indexes. AWS runs backups, patching, Multi-AZ. |
| DocumentDB | Managed documents | MongoDB Atlas | Atlas already taught me managed MongoDB: connection string, backups, no server for me to own. |
| Cognito | App login and tokens | Auth0, NextAuth, Passport | Login, token or session, protect the API on the server. |
| Secrets Manager | Runtime secrets | Vercel env vars | Secrets stay out of Git and out of the client bundle. |
| CloudWatch | Logs and alarms | Vercel logs, LangSmith, Phoenix | I already debug from logs and traces. CloudWatch is that on AWS. |
| CodePipeline | Build and deploy | GitHub, GitHub Actions | PR checks, then deploy main. Same CI/CD habit. |
| Step Functions | Multi-step workflow | n8n | I already chained steps and retries. Step Functions is that graph on AWS. |
| Bedrock | Hosted model API | OpenAI API, Anthropic API | Call a model from the app. Bedrock is the AWS version of that. |
| AppSync | Managed GraphQL | GraphQL study, REST in production | I know schema, query, mutation, resolver. AppSync hosts that API on AWS. |
| OpenSearch | Search | Search and vector study | Full-text and filtered search, not the primary transactional database. |
| Kinesis | Live event stream | ThingWorx live machine data | High-volume events in, consumers and dashboards out. |

Do not claim Redis, Kafka, or Kubernetes production work unless that is true. You can still explain ElastiCache, Kinesis, and EKS as the AWS names for those jobs.

---

## Part 14 — Lines to say in the interview

### If they ask whether you know AWS

> I have not been the person who owned IAM, VPCs, and production deploys on AWS. I do know the service map. S3 stores files. CloudFront caches them. Route 53 is DNS. API Gateway or a load balancer is the front door. Lambda, ECS, or EC2 runs the code. RDS holds PostgreSQL. IAM decides which service can touch which resource. CloudWatch is logs and alarms.

### If they ask about S3, with Cloudinary as the example

> On WomensSpot and Coolbananas I used Cloudinary for image upload and delivery. The app sent the file to a media service, stored the returned URL, and the browser loaded the image from a CDN. On AWS I would put the file in a private S3 bucket, serve it through CloudFront with Origin Access Control so the bucket is not public, and use a short-lived presigned URL for the upload. If the image must be resized, an S3 event can trigger Lambda.

### If they ask how a publishing site would sit on AWS

> Readers hit Route 53 and CloudFront. Static assets and article media live in S3. The Node or GraphQL API runs on ECS or behind API Gateway and Lambda. PostgreSQL runs on RDS. Login can stay on Auth0 or move to Cognito. Editors upload media to S3. CloudWatch watches errors and latency. GitHub Actions or CodePipeline builds and deploys. I would follow the account that already exists, not rebuild it on day one.

### If they ask what you would learn first on the job

> IAM roles for the app, how this team deploys, where logs live, how S3 and CloudFront are set for media, and how RDS is backed up. Those five answers tell me how to ship without breaking production.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Region | Geographic AWS area that contains multiple Availability Zones |
| Availability Zone | Isolated data-center group inside a Region |
| Route 53 | DNS and health-aware traffic routing |
| S3 | Object storage for files, media, backups, and data lakes |
| CloudFront | CDN that caches content at edge locations |
| ALB | HTTP load balancer across healthy targets |
| API Gateway | Managed front door for REST, HTTP, and WebSocket APIs |
| WAF | Rules that block bad web requests |
| Shield | DDoS protection; Standard is automatic, Advanced is paid |
| ACM | TLS certificates for HTTPS on AWS endpoints |
| Cognito | Managed app user pools, login, and tokens |
| EC2 | Rented virtual machines |
| Lightsail | Simplified VPS for small sites |
| ECS | AWS container orchestrator |
| Fargate | Serverless compute for ECS or EKS tasks |
| EKS | Managed Kubernetes |
| Lambda | Serverless functions and related serverless compute |
| EBS | Block disk for one EC2 instance |
| EFS | Shared network file system |
| Secrets Manager | Encrypted store for credentials |
| Parameter Store | Config values and non-rotated settings |
| AppConfig | Feature flags and runtime config |
| RDS | Managed relational databases |
| Aurora | AWS MySQL- and PostgreSQL-compatible relational engine |
| DynamoDB | Managed key-value and document database |
| DocumentDB | Managed MongoDB-compatible document database |
| Keyspaces | Managed Cassandra-compatible database |
| Neptune | Graph database |
| OpenSearch | Search and log analytics engine |
| DMS | Database migration into AWS |
| ElastiCache | Managed in-memory cache |
| MemoryDB | Durable in-memory Valkey and Redis OSS database |
| Bedrock | API for hosted foundation models |
| SageMaker | Build, train, and host machine learning models |
| Rekognition | Image and video analysis |
| Polly | Text to speech |
| Transcribe | Speech to text |
| SNS | Pub/sub topics |
| SQS | Message queues |
| EventBridge | Event bus and routing rules |
| EventBridge Scheduler | Cron and one-time scheduled invokes |
| Step Functions | Multi-step workflow state machines |
| MWAA | Managed Apache Airflow |
| Athena | SQL on files in S3 |
| Glue | Serverless ETL and data catalog |
| EMR | Managed Spark and Hadoop clusters |
| Redshift | Columnar data warehouse |
| QuickSight | BI dashboards |
| Kinesis Data Streams | Real-time stream ingest |
| Data Firehose | Buffered delivery of streams to S3 and other stores |
| CloudWatch | Logs, metrics, dashboards, and alarms |
| CloudTrail | Audit log of AWS API calls |
| AWS Config | Resource compliance over time |
| X-Ray | Request traces; new apps should use OpenTelemetry |
| CodeBuild | Managed build and test |
| CodeDeploy | Deploy to EC2, Lambda, or ECS |
| CodePipeline | CI/CD pipeline across stages |
| CloudFormation | YAML or JSON infrastructure templates |
| CDK | Infrastructure as code in a programming language |
| Amplify | Scaffolded AWS hosting for web apps |
| AppSync | Managed GraphQL API |
| IAM | Users, roles, and policies for AWS access |
| Identity Center | Company SSO into AWS accounts |
| VPC | Private network for your AWS resources |
| PrivateLink | Private access to services without public internet |
| Well-Architected | AWS review frame: operations, security, reliability, performance, cost, sustainability |
| Multi-AZ | Synchronous standby in another AZ for failover, not for read traffic |
| Read replica | Asynchronous copy that serves read queries |
| OAC | CloudFront Origin Access Control so only CloudFront can read a private S3 bucket |
| Cold start | Extra latency when Lambda must create a new execution environment |
| RDS Proxy | Connection pool between Lambda or many app instances and RDS |
| DLQ | Dead-letter queue for messages that failed processing |

---

## Part 15 — What impresses more than extra service names

Interviewers already expect the six job-post names. What shows reading is a design choice, a failure mode, and a security default. Learn this part after Parts 1–14. Do not recite it as a list.

### Well-Architected Framework

AWS reviews a workload against six pillars: **operational excellence**, **security**, **reliability**, **performance efficiency**, **cost optimization**, and **sustainability**. A review is a conversation about trade-offs. A cheaper dev setup can accept weaker reliability. A public news site usually pays for Multi-AZ and CloudFront.

Say:

> I would not start from a service list. I would ask how this product fails, who can access media and data, how we deploy, and what a spike costs. That is the Well-Architected habit.

### Decisions worth being able to make

**Lambda or ECS?** Lambda for short jobs, webhooks, S3 events, and uneven traffic. ECS or EC2 for a long-running Node or GraphQL server that holds connections, needs local state, or stays busy all day.

**API Gateway or ALB?** API Gateway in front of Lambda and for throttling plus API keys. ALB in front of containers or EC2 that already speak HTTP.

**Multi-AZ or read replica?** **Multi-AZ** keeps a synchronous standby in another AZ and fails over. The standby does **not** serve reads. A **read replica** is asynchronous and **does** serve reads. Production PostgreSQL often uses both: Multi-AZ for survival, a replica for heavy reads.

**S3 upload path?** Browser asks the API for a short-lived **presigned URL**, uploads straight to S3, API stores the object key. The file does not pass through the Node process. Keep the bucket private.

**Private media on CloudFront?** Use **Origin Access Control (OAC)**. The bucket policy allows only that CloudFront distribution. Viewers use CloudFront URLs. For private files, use CloudFront signed URLs or signed cookies. Do not make the bucket public just because CloudFront is in front of it.

### Failure modes that show you have read

**Lambda cold start.** The first invoke after idle creates an environment and is slower. Later invokes reuse a warm environment. **Provisioned concurrency** pre-warms environments and costs extra. **Reserved concurrency** caps how far one function can scale so it cannot exhaust the account pool or the database.

**Lambda plus RDS connections.** Each concurrent Lambda can open a database connection. A traffic spike can exhaust PostgreSQL. **RDS Proxy** pools connections and can keep app connections during failover.

**CloudFront cache.** After you replace `hero.jpg` at the same key, edges may still serve the old file until TTL expires. Use a new filename or an invalidation. Cache public assets. Do not cache private editorial HTML on a shared public cache.

**SQS retries.** A consumer can see the same message twice. Handlers must be **idempotent**: processing twice must not create two charges or two publish events. Failed messages go to a **dead-letter queue**.

**RDS failover.** Multi-AZ failover drops connections for a short time. The app must reconnect. RDS Proxy helps.

**Public S3.** The classic AWS incident is a public bucket. Block Public Access stays on. CloudTrail shows who changed it. AWS Config can alarm on it.

### Security defaults to mention once

- App code uses an **IAM role**, not a long-lived access key in `.env` on a laptop or in the frontend.
- Least privilege: the API role can write one media prefix, not `s3:*` on every bucket.
- Secrets live in Secrets Manager or the platform secret store. Rotate database passwords.
- RDS stays in a private subnet. The security group allows the app, not the internet.
- HTTPS everywhere. ACM on CloudFront, ALB, or API Gateway.
- Separate **accounts** for production and non-production. An AWS account is a hard blast-radius boundary.

### Cost points that sound practical

You pay for running compute, stored GB, requests, and data transfer out to the internet. Data from S3 or ALB **to CloudFront** is free; CloudFront bills transfer to the viewer. Stop idle EC2. Prefer S3 lifecycle rules for old exports. Lambda and Aurora serverless fit uneven traffic. A forgotten NAT gateway, idle load balancer, or oversized RDS instance is a common bill surprise.

### Publishing and media, because this role sits there

Readers: Route 53 → CloudFront → S3 for assets, API for article JSON. Editors: authenticated upload to S3, optional Lambda for thumbnails, RDS for article records. Search can be PostgreSQL first; OpenSearch when full-text and facets outgrow SQL. Bedrock can draft or tag, with an editor still publishing. Wizeline is an AWS partner with media and AI work. Use that as company context. Do not claim you built their Bedrock newsroom agent.

### Questions that show interest

Ask one or two, then stop:

- Is this product on ECS, Lambda, or EC2 today?
- Are media files on S3 and CloudFront, and is the bucket private with OAC?
- Is PostgreSQL on RDS Multi-AZ, and do you use read replicas?
- How do deploys and rollbacks work: GitHub Actions, CodePipeline, or something else?
- Where do developers look first when production fails: CloudWatch, X-Ray, or another tool?

### What not to do

Do not list 50 services. Do not say you have production AWS if you do not. Do not invent Redis, Kafka, or Kubernetes war stories. One honest map plus one design choice is stronger than a memorized catalog.

Say:

> I have been reading the request path, IAM, private S3 with CloudFront, Multi-AZ versus read replicas, and Lambda limits such as cold starts and database connections. I have not run those in an AWS account yet. I would learn this team's actual setup first, then ship a small change with their patterns.

---

*Study aid. The video supplies the outline. Service names, limits, and practices in this file match current AWS documentation. Interview lines assume no production AWS ownership.*
