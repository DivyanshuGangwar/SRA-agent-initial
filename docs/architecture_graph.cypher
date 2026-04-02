// ============================================================================
// PERSONAL ASSISTANT — AWS SERVERLESS ARCHITECTURE
// Neo4j Graph Database Representation
//
// Import: Open Neo4j Browser → paste this entire script → Run
// ============================================================================

// --- CLEANUP (run first if re-importing) ---
// MATCH (n) DETACH DELETE n;

// ============================================================================
// 1. NODE CREATION — Infrastructure Components
// ============================================================================

// --- User ---
CREATE (user:User {
  name: 'User',
  description: 'End user accessing the personal assistant via web browser'
})

// --- Frontend ---
CREATE (frontend:Frontend {
  name: 'Next.js App',
  framework: 'Next.js 14',
  rendering: 'Static Export (SSG)',
  stateManagement: 'Zustand',
  uiFramework: 'Tailwind CSS',
  authLibrary: 'AWS Amplify v6',
  pages: 'login, signup, chat, tasks, documents, settings',
  description: 'React SPA with real-time WebSocket chat, task management, document upload'
})

// --- CDN ---
CREATE (cloudfront:CDN {
  name: 'CloudFront',
  service: 'Amazon CloudFront',
  distributionId: 'E3G16T66QLXA1K',
  domain: 'd2nj2f0qoqcemc.cloudfront.net',
  priceClass: 'PriceClass_100',
  originAccess: 'OAC (SigV4)',
  spaRouting: 'true',
  errorPages: '403/404 → /index.html',
  cacheTTL: '1h default, 365d for static assets',
  description: 'Global CDN with SPA routing, serves static frontend from S3'
})

// --- S3 Buckets ---
CREATE (s3Frontend:Bucket {
  name: 'personal-assistant-dev-frontend',
  service: 'Amazon S3',
  purpose: 'frontend-hosting',
  versioning: 'enabled',
  publicAccess: 'blocked',
  description: 'Hosts Next.js static export (HTML, JS, CSS, images)'
})

CREATE (s3Documents:Bucket {
  name: 'personal-assistant-dev-documents',
  service: 'Amazon S3',
  purpose: 'document-storage',
  versioning: 'enabled',
  publicAccess: 'blocked',
  cors: 'PUT/POST allowed',
  lifecycle: '90 days → INTELLIGENT_TIERING',
  keyPattern: 'documents/{userId}/{docId}/{filename}',
  description: 'Stores user-uploaded files for RAG knowledge base ingestion'
})

CREATE (s3Lambda:Bucket {
  name: 'personal-assistant-dev-lambda-packages',
  service: 'Amazon S3',
  purpose: 'code-deployment',
  versioning: 'enabled',
  publicAccess: 'blocked',
  description: 'Stores Lambda deployment zips and shared layer packages'
})

// --- Authentication ---
CREATE (cognito:Auth {
  name: 'Cognito User Pool',
  service: 'Amazon Cognito',
  userPoolId: 'us-east-1_TsLhdutpO',
  appClientId: '5g2hs1pqltkmgju6qtpn0jiptf',
  authFlows: 'USER_PASSWORD_AUTH, USER_SRP_AUTH, REFRESH_TOKEN_AUTH',
  verification: 'Email code',
  passwordPolicy: '8+ chars, upper, lower, numbers',
  idTokenValidity: '1 hour',
  accessTokenValidity: '1 hour',
  refreshTokenValidity: '30 days',
  description: 'User registration, login, JWT token issuance and validation'
})

// --- API Gateways ---
CREATE (wsApi:API {
  name: 'WebSocket API',
  service: 'Amazon API Gateway v2',
  protocol: 'WebSocket',
  apiId: 'wjppt42qxi',
  url: 'wss://wjppt42qxi.execute-api.us-east-1.amazonaws.com/dev',
  authType: 'Lambda REQUEST authorizer',
  routeSelection: '$request.body.action',
  routes: '$connect, $disconnect, sendMessage',
  throttleBurst: 100,
  throttleRate: 50,
  description: 'Real-time bidirectional WebSocket for chat streaming'
})

CREATE (restApi:API {
  name: 'REST API',
  service: 'Amazon API Gateway v1',
  protocol: 'HTTPS REST',
  apiId: 'ipdkz4yx01',
  url: 'https://ipdkz4yx01.execute-api.us-east-1.amazonaws.com/dev/v1',
  authType: 'Cognito USER_POOLS authorizer',
  cors: 'enabled on all resources',
  endpoints: '/conversations, /tasks, /documents, /users/preferences',
  description: 'RESTful API for CRUD operations on conversations, tasks, documents, preferences'
})

// --- Lambda Functions ---
CREATE (lambdaAuthorizer:Lambda {
  name: 'authorizer',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-authorizer',
  handler: 'authorizer.handler',
  runtime: 'python3.12',
  timeout: 10,
  memoryMB: 128,
  role: 'chat-lambda-role',
  codePackage: 'handler-chat.zip',
  description: 'Validates JWT tokens on WebSocket $connect. Fetches Cognito JWKS, verifies RSA signature, extracts user sub, returns IAM Allow/Deny policy'
})

CREATE (lambdaChatConnect:Lambda {
  name: 'chat-connect',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-chat-connect',
  handler: 'connect.handler',
  runtime: 'python3.12',
  timeout: 10,
  memoryMB: 128,
  role: 'chat-lambda-role',
  codePackage: 'handler-chat.zip',
  description: 'Registers WebSocket connectionId → userId mapping in DynamoDB connections table with 2hr TTL'
})

CREATE (lambdaChatDisconnect:Lambda {
  name: 'chat-disconnect',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-chat-disconnect',
  handler: 'disconnect.handler',
  runtime: 'python3.12',
  timeout: 10,
  memoryMB: 128,
  role: 'chat-lambda-role',
  codePackage: 'handler-chat.zip',
  description: 'Removes WebSocket connection record from DynamoDB on client disconnect'
})

CREATE (lambdaChatMessage:Lambda {
  name: 'chat-message',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-chat-message',
  handler: 'message.handler',
  runtime: 'python3.12',
  timeout: 120,
  memoryMB: 256,
  role: 'chat-lambda-role',
  codePackage: 'handler-chat.zip',
  description: 'Core orchestrator: (1) lookup user from connection, (2) create/load conversation, (3) save user message, (4) load chat history, (5) optional RAG retrieval, (6) stream Bedrock response via ConverseStream, (7) push chunks via WebSocket @connections, (8) save assistant message'
})

CREATE (lambdaApiConversations:Lambda {
  name: 'api-conversations',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-api-conversations',
  handler: 'conversations.handler',
  runtime: 'python3.12',
  timeout: 30,
  memoryMB: 128,
  role: 'api-lambda-role',
  codePackage: 'handler-api.zip',
  description: 'REST CRUD: GET /conversations (list), GET /conversations/{id} (detail), DELETE /conversations/{id}'
})

CREATE (lambdaApiTasks:Lambda {
  name: 'api-tasks',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-api-tasks',
  handler: 'tasks.handler',
  runtime: 'python3.12',
  timeout: 30,
  memoryMB: 128,
  role: 'api-lambda-role',
  codePackage: 'handler-api.zip',
  description: 'REST CRUD: POST/GET /tasks, GET/PUT/DELETE /tasks/{id}. Creates EventBridge Scheduler schedules for tasks with dueDate/recurrence'
})

CREATE (lambdaApiDocuments:Lambda {
  name: 'api-documents',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-api-documents',
  handler: 'documents.handler',
  runtime: 'python3.12',
  timeout: 30,
  memoryMB: 128,
  role: 'api-lambda-role',
  codePackage: 'handler-api.zip',
  description: 'REST: POST /documents/presigned-url (S3 presigned PUT URL), GET /documents (list), DELETE /documents'
})

CREATE (lambdaApiUsers:Lambda {
  name: 'api-users',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-api-users',
  handler: 'users.handler',
  runtime: 'python3.12',
  timeout: 30,
  memoryMB: 128,
  role: 'api-lambda-role',
  codePackage: 'handler-api.zip',
  description: 'REST: GET/PUT /users/preferences — manage default model, KB toggle, history limit, email notifications'
})

CREATE (lambdaTaskExecutor:Lambda {
  name: 'task-executor',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-task-executor',
  handler: 'task_executor.handler',
  runtime: 'python3.12',
  timeout: 300,
  memoryMB: 256,
  role: 'event-lambda-role',
  codePackage: 'handler-events.zip',
  description: 'Executes scheduled task actions: sends emails via SES (optionally generates body with Bedrock), sends reminders, updates task status'
})

CREATE (lambdaKbSync:Lambda {
  name: 'kb-sync',
  service: 'AWS Lambda',
  functionName: 'personal-assistant-dev-kb-sync',
  handler: 'kb_sync.handler',
  runtime: 'python3.12',
  timeout: 300,
  memoryMB: 128,
  role: 'event-lambda-role',
  codePackage: 'handler-events.zip',
  description: 'Triggered by SQS on document upload. Calls Bedrock StartIngestionJob to index document into Knowledge Base for RAG'
})

// --- Lambda Layer ---
CREATE (lambdaLayer:Layer {
  name: 'common-layer',
  service: 'AWS Lambda Layer',
  runtime: 'python3.12',
  contents: 'common/ (config, auth, exceptions, response, logging), models/ (Pydantic), services/ (bedrock, conversation, websocket, task, document, email), dependencies (boto3, pydantic, ulid-py, PyJWT)',
  description: 'Shared code layer used by all 10 Lambda functions — includes business logic, data models, and Python dependencies'
})

// --- DynamoDB Tables ---
CREATE (tblConversations:Table {
  name: 'conversations',
  service: 'Amazon DynamoDB',
  tableName: 'personal-assistant-dev-conversations',
  hashKey: 'userId',
  sortKey: 'conversationId',
  gsi: 'updatedAt-index (userId, updatedAt)',
  pitr: 'enabled',
  billingMode: 'PAY_PER_REQUEST',
  attributes: 'title, lastMessage, messageCount, createdAt, updatedAt',
  description: 'Stores conversation metadata — title, timestamps, message count, last message preview. Also stores user preferences (SK=preferences)'
})

CREATE (tblMessages:Table {
  name: 'messages',
  service: 'Amazon DynamoDB',
  tableName: 'personal-assistant-dev-messages',
  hashKey: 'conversationId',
  sortKey: 'sk (timestamp#messageId)',
  pitr: 'enabled',
  billingMode: 'PAY_PER_REQUEST',
  attributes: 'role, content, sources, createdAt',
  description: 'Stores all chat messages ordered by timestamp. Loaded as conversation context for Bedrock Converse API'
})

CREATE (tblTasks:Table {
  name: 'tasks',
  service: 'Amazon DynamoDB',
  tableName: 'personal-assistant-dev-tasks',
  hashKey: 'userId',
  sortKey: 'taskId',
  gsi: 'status-index (userId, status)',
  pitr: 'enabled',
  billingMode: 'PAY_PER_REQUEST',
  attributes: 'title, description, status, actions, dueDate, recurrence, lastRunAt',
  description: 'Stores tasks with status tracking (pending/in_progress/completed/failed) and optional scheduling metadata'
})

CREATE (tblConnections:Table {
  name: 'connections',
  service: 'Amazon DynamoDB',
  tableName: 'personal-assistant-dev-connections',
  hashKey: 'connectionId',
  ttl: 'enabled (ttl attribute, 2hr)',
  billingMode: 'PAY_PER_REQUEST',
  attributes: 'userId, connectedAt, ttl',
  description: 'Maps active WebSocket connection IDs to user IDs. Auto-expires stale connections after 2 hours via TTL'
})

CREATE (tblDocuments:Table {
  name: 'documents',
  service: 'Amazon DynamoDB',
  tableName: 'personal-assistant-dev-documents',
  hashKey: 'userId',
  sortKey: 'documentId',
  billingMode: 'PAY_PER_REQUEST',
  attributes: 'filename, contentType, s3Key, size, status, createdAt',
  description: 'Tracks uploaded documents and their Knowledge Base indexing status (uploading/indexing/ready/failed)'
})

// --- Bedrock Models ---
CREATE (novaMicro:Model {
  name: 'Nova Micro',
  service: 'Amazon Bedrock',
  modelId: 'us.amazon.nova-micro-v1:0',
  provider: 'Amazon',
  contextWindow: '128K tokens',
  pricing: '$0.035/M input, $0.14/M output',
  api: 'Converse, ConverseStream',
  purpose: 'primary-chat',
  description: 'Primary chat LLM — cheapest Nova model. Used for conversational responses and email content generation via ConverseStream API'
})

CREATE (novaLite:Model {
  name: 'Nova Lite',
  service: 'Amazon Bedrock',
  modelId: 'us.amazon.nova-lite-v1:0',
  provider: 'Amazon',
  contextWindow: '300K tokens',
  pricing: '$0.06/M input, $0.24/M output',
  api: 'Converse, ConverseStream',
  purpose: 'rag-chat',
  description: 'RAG-enhanced LLM with large context window. Used when Knowledge Base context is injected into system prompt'
})

CREATE (titanEmbed:Model {
  name: 'Titan Embed Text V2',
  service: 'Amazon Bedrock',
  modelId: 'amazon.titan-embed-text-v2:0',
  provider: 'Amazon',
  dimensions: 1024,
  pricing: '$0.02/M tokens',
  purpose: 'embeddings',
  description: 'Generates vector embeddings for documents during Knowledge Base ingestion'
})

// --- Knowledge Base ---
CREATE (knowledgeBase:KnowledgeBase {
  name: 'Bedrock Knowledge Base',
  service: 'Amazon Bedrock Knowledge Bases',
  vectorStore: 'S3 Vectors (recommended) or OpenSearch Serverless',
  retrieveAPI: 'bedrock-agent-runtime:Retrieve',
  ingestAPI: 'bedrock-agent:StartIngestionJob',
  topK: 5,
  description: 'RAG vector search over user-uploaded documents. Returns relevant chunks that get injected into the system prompt before LLM inference'
})

// --- SQS Queues ---
CREATE (sqsDocProcessing:Queue {
  name: 'doc-processing',
  service: 'Amazon SQS',
  queueName: 'personal-assistant-dev-doc-processing',
  visibilityTimeout: '360s',
  messageRetention: '24 hours',
  maxReceives: 3,
  description: 'Buffers S3 document upload events and triggers kb-sync Lambda for Knowledge Base ingestion'
})

CREATE (sqsDLQ:Queue {
  name: 'doc-processing-dlq',
  service: 'Amazon SQS',
  queueName: 'personal-assistant-dev-doc-processing-dlq',
  messageRetention: '14 days',
  description: 'Dead letter queue — captures messages that failed processing after 3 attempts for manual inspection'
})

// --- EventBridge Scheduler ---
CREATE (scheduler:Scheduler {
  name: 'EventBridge Scheduler',
  service: 'Amazon EventBridge Scheduler',
  scheduleGroup: 'personal-assistant-dev-tasks',
  executionRole: 'scheduler-role',
  description: 'Creates dynamic one-time or recurring schedules for tasks. Invokes task-executor Lambda at the scheduled time'
})

// --- SES ---
CREATE (ses:Email {
  name: 'SES',
  service: 'Amazon Simple Email Service',
  capabilities: 'SendEmail, SendRawEmail',
  description: 'Sends outbound emails for task actions (reminders, notifications) with optional HTML body'
})

// --- CloudWatch ---
CREATE (cloudwatch:Logging {
  name: 'CloudWatch Logs',
  service: 'Amazon CloudWatch',
  logGroups: '/aws/lambda/personal-assistant-dev-*',
  description: 'Centralized logging for all Lambda functions — structured JSON logs with configurable log level'
})

// --- Workflow Nodes (Data Flow Representations) ---
CREATE (wfChat:Workflow {
  name: 'Chat Flow',
  description: 'Real-time conversational AI: User sends message via WebSocket → Lambda orchestrates DynamoDB history + Bedrock LLM → streams response back chunk by chunk',
  steps: '1.WebSocket connect → 2.Send message → 3.Lookup user → 4.Create/load conversation → 5.Save user msg → 6.Load history → 7.Bedrock ConverseStream → 8.Push chunks via WS → 9.Save assistant msg'
})

CREATE (wfRAG:Workflow {
  name: 'RAG Flow',
  description: 'Retrieval-Augmented Generation: Same as Chat Flow but with Knowledge Base retrieval injected before LLM call',
  steps: '1.User enables KB toggle → 2.chat-message retrieves top-K chunks from KB → 3.Injects context into system prompt → 4.Bedrock generates grounded response with citations'
})

CREATE (wfDocUpload:Workflow {
  name: 'Document Upload Flow',
  description: 'Browser-to-Knowledge-Base pipeline: presigned URL → direct S3 upload → async ingestion via SQS → Bedrock KB indexing',
  steps: '1.Request presigned URL → 2.Upload to S3 → 3.S3 event notification → 4.SQS queue → 5.kb-sync Lambda → 6.Bedrock StartIngestionJob → 7.Document becomes searchable'
})

CREATE (wfTaskSchedule:Workflow {
  name: 'Task Scheduling Flow',
  description: 'Automated task execution: create task with schedule → EventBridge triggers at time → Lambda executes actions (email, reminders)',
  steps: '1.Create task via REST → 2.Save to DynamoDB → 3.Create EventBridge schedule → 4.At scheduled time invoke task-executor → 5.Generate content with Bedrock → 6.Send email via SES → 7.Update task status'
})

// ============================================================================
// 2. RELATIONSHIPS — Dependencies & Data Flows
// ============================================================================

// --- Frontend Delivery ---
MATCH (user:User), (cloudfront:CDN), (frontend:Frontend), (s3Frontend:Bucket {purpose: 'frontend-hosting'})
CREATE (user)-[:ACCESSES {protocol: 'HTTPS', description: 'Browser loads web application'}]->(cloudfront)
CREATE (cloudfront)-[:SERVES {protocol: 'HTTPS', caching: 'aggressive for static', description: 'CDN serves static assets with SPA routing'}]->(frontend)
CREATE (cloudfront)-[:READS_FROM {protocol: 'OAC SigV4', description: 'Origin Access Control fetches objects from S3'}]->(s3Frontend)
CREATE (frontend)-[:HOSTED_IN {description: 'Static HTML/JS/CSS files stored in S3'}]->(s3Frontend)

// --- Authentication ---
MATCH (user:User), (cognito:Auth), (frontend:Frontend)
CREATE (user)-[:AUTHENTICATES_WITH {method: 'email + password', flow: 'USER_SRP_AUTH', description: 'User signs up/logs in via Cognito'}]->(cognito)
CREATE (cognito)-[:ISSUES_TOKEN {tokenType: 'JWT (id, access, refresh)', validity: '1hr/1hr/30d', description: 'Returns signed JWT tokens after successful authentication'}]->(user)
CREATE (frontend)-[:USES_SDK {library: 'AWS Amplify v6', description: 'Frontend uses Amplify Auth for Cognito integration'}]->(cognito)

// --- User → APIs ---
MATCH (user:User), (wsApi:API {protocol: 'WebSocket'}), (restApi:API {protocol: 'HTTPS REST'})
CREATE (user)-[:CONNECTS_VIA {protocol: 'wss://', tokenParam: 'query string ?token=JWT', description: 'Real-time WebSocket for chat streaming'}]->(wsApi)
CREATE (user)-[:CONNECTS_VIA {protocol: 'HTTPS', authHeader: 'Authorization: Bearer JWT', description: 'REST API calls for CRUD operations'}]->(restApi)

// --- WebSocket API → Lambdas ---
MATCH (wsApi:API {protocol: 'WebSocket'}), (auth:Lambda {name: 'authorizer'}), (cc:Lambda {name: 'chat-connect'}), (cd:Lambda {name: 'chat-disconnect'}), (cm:Lambda {name: 'chat-message'})
CREATE (wsApi)-[:AUTHORIZES {route: '$connect', method: 'REQUEST', identitySource: 'querystring.token', description: 'Validates JWT before allowing WebSocket connection'}]->(auth)
CREATE (wsApi)-[:ROUTES_TO {route: '$connect', description: 'After auth succeeds, registers connection'}]->(cc)
CREATE (wsApi)-[:ROUTES_TO {route: '$disconnect', description: 'Client disconnects, cleanup connection'}]->(cd)
CREATE (wsApi)-[:ROUTES_TO {route: 'sendMessage', routeKey: '$request.body.action', description: 'User sends chat message for processing'}]->(cm)

// --- REST API → Lambdas ---
MATCH (restApi:API {protocol: 'HTTPS REST'}), (cognito:Auth),
      (lc:Lambda {name: 'api-conversations'}), (lt:Lambda {name: 'api-tasks'}),
      (ld:Lambda {name: 'api-documents'}), (lu:Lambda {name: 'api-users'})
CREATE (restApi)-[:AUTHORIZES {method: 'COGNITO_USER_POOLS', description: 'All REST endpoints require valid Cognito JWT'}]->(cognito)
CREATE (restApi)-[:ROUTES_TO {route: '/v1/conversations, /v1/conversations/{id}', methods: 'GET, DELETE', description: 'Conversation list, detail, delete'}]->(lc)
CREATE (restApi)-[:ROUTES_TO {route: '/v1/tasks, /v1/tasks/{id}', methods: 'GET, POST, PUT, DELETE', description: 'Full task CRUD with scheduling'}]->(lt)
CREATE (restApi)-[:ROUTES_TO {route: '/v1/documents, /v1/documents/presigned-url', methods: 'GET, POST, DELETE', description: 'Document management and presigned upload URLs'}]->(ld)
CREATE (restApi)-[:ROUTES_TO {route: '/v1/users/preferences', methods: 'GET, PUT', description: 'User preference management'}]->(lu)

// --- Lambda Layer ---
MATCH (layer:Layer),
      (l1:Lambda {name: 'authorizer'}), (l2:Lambda {name: 'chat-connect'}),
      (l3:Lambda {name: 'chat-disconnect'}), (l4:Lambda {name: 'chat-message'}),
      (l5:Lambda {name: 'api-conversations'}), (l6:Lambda {name: 'api-tasks'}),
      (l7:Lambda {name: 'api-documents'}), (l8:Lambda {name: 'api-users'}),
      (l9:Lambda {name: 'task-executor'}), (l10:Lambda {name: 'kb-sync'})
CREATE (l1)-[:USES_LAYER {description: 'Shared code: auth, config, services'}]->(layer)
CREATE (l2)-[:USES_LAYER {description: 'Shared code: websocket_service, config'}]->(layer)
CREATE (l3)-[:USES_LAYER {description: 'Shared code: websocket_service, config'}]->(layer)
CREATE (l4)-[:USES_LAYER {description: 'Shared code: all services, models'}]->(layer)
CREATE (l5)-[:USES_LAYER {description: 'Shared code: conversation_service'}]->(layer)
CREATE (l6)-[:USES_LAYER {description: 'Shared code: task_service'}]->(layer)
CREATE (l7)-[:USES_LAYER {description: 'Shared code: document_service'}]->(layer)
CREATE (l8)-[:USES_LAYER {description: 'Shared code: config, response'}]->(layer)
CREATE (l9)-[:USES_LAYER {description: 'Shared code: task_service, email_service, bedrock_service'}]->(layer)
CREATE (l10)-[:USES_LAYER {description: 'Shared code: document_service, config'}]->(layer)

// --- Code Storage ---
MATCH (s3Lambda:Bucket {purpose: 'code-deployment'}), (layer:Layer)
CREATE (s3Lambda)-[:STORES_CODE {objects: 'handler-chat.zip, handler-api.zip, handler-events.zip, lambda-layer.zip', description: 'Lambda deployment packages and shared layer'}]->(layer)

// --- chat-connect → DynamoDB ---
MATCH (cc:Lambda {name: 'chat-connect'}), (tblConn:Table {name: 'connections'})
CREATE (cc)-[:WRITES_TO {operation: 'PutItem', data: 'connectionId, userId, connectedAt, ttl', description: 'Register new WebSocket connection with 2hr TTL'}]->(tblConn)

// --- chat-disconnect → DynamoDB ---
MATCH (cd:Lambda {name: 'chat-disconnect'}), (tblConn:Table {name: 'connections'})
CREATE (cd)-[:WRITES_TO {operation: 'DeleteItem', data: 'connectionId', description: 'Remove connection record on disconnect'}]->(tblConn)

// --- chat-message → DynamoDB (core read/write) ---
MATCH (cm:Lambda {name: 'chat-message'}),
      (tblConn:Table {name: 'connections'}),
      (tblConv:Table {name: 'conversations'}),
      (tblMsg:Table {name: 'messages'})
CREATE (cm)-[:READS_FROM {operation: 'GetItem', data: 'userId from connectionId', description: 'Look up which user owns this WebSocket connection'}]->(tblConn)
CREATE (cm)-[:READS_FROM {operation: 'GetItem', data: 'conversation metadata', description: 'Load existing conversation or validate ownership'}]->(tblConv)
CREATE (cm)-[:WRITES_TO {operation: 'PutItem', data: 'new conversation', description: 'Create conversation on first message with auto-generated title'}]->(tblConv)
CREATE (cm)-[:WRITES_TO {operation: 'UpdateItem', data: 'updatedAt, lastMessage, messageCount', description: 'Update conversation metadata after each message'}]->(tblConv)
CREATE (cm)-[:READS_FROM {operation: 'Query', data: 'last N messages by timestamp', description: 'Load conversation history as context for Bedrock Converse API'}]->(tblMsg)
CREATE (cm)-[:WRITES_TO {operation: 'PutItem', data: 'user message (role=user)', description: 'Persist user message before LLM call'}]->(tblMsg)
CREATE (cm)-[:WRITES_TO {operation: 'PutItem', data: 'assistant message (role=assistant)', description: 'Persist complete assistant response after streaming finishes'}]->(tblMsg)

// --- chat-message → Bedrock (LLM) ---
MATCH (cm:Lambda {name: 'chat-message'}), (novaMicro:Model {purpose: 'primary-chat'}), (novaLite:Model {purpose: 'rag-chat'})
CREATE (cm)-[:STREAMS_FROM {api: 'bedrock-runtime:ConverseStream', description: 'Streams LLM response token by token for real-time chat'}]->(novaMicro)
CREATE (cm)-[:STREAMS_FROM {api: 'bedrock-runtime:ConverseStream', condition: 'when RAG context injected', description: 'Uses larger context model when Knowledge Base chunks are added'}]->(novaLite)

// --- chat-message → Knowledge Base (RAG) ---
MATCH (cm:Lambda {name: 'chat-message'}), (kb:KnowledgeBase)
CREATE (cm)-[:RETRIEVES_FROM {api: 'bedrock-agent-runtime:Retrieve', topK: 5, condition: 'useKnowledgeBase=true', description: 'Fetches top-K relevant document chunks matching user query'}]->(kb)

// --- chat-message → WebSocket (push response) ---
MATCH (cm:Lambda {name: 'chat-message'}), (wsApi:API {protocol: 'WebSocket'})
CREATE (cm)-[:PUSHES_TO {api: 'apigatewaymanagementapi:PostToConnection', data: 'text chunks, conversationCreated, end signal, errors', description: 'Streams response chunks back to client via WebSocket @connections API'}]->(wsApi)

// --- api-conversations → DynamoDB ---
MATCH (lc:Lambda {name: 'api-conversations'}), (tblConv:Table {name: 'conversations'}), (tblMsg:Table {name: 'messages'})
CREATE (lc)-[:READS_FROM {operation: 'Query', data: 'user conversations ordered by updatedAt', description: 'List all conversations for a user'}]->(tblConv)
CREATE (lc)-[:READS_FROM {operation: 'GetItem + Query', data: 'conversation detail + messages', description: 'Get single conversation with message history'}]->(tblMsg)
CREATE (lc)-[:WRITES_TO {operation: 'DeleteItem + BatchWriteItem', data: 'conversation + all messages', description: 'Delete conversation and cascade delete all messages'}]->(tblConv)

// --- api-tasks → DynamoDB + Scheduler ---
MATCH (lt:Lambda {name: 'api-tasks'}), (tblTasks:Table {name: 'tasks'}), (scheduler:Scheduler)
CREATE (lt)-[:READS_FROM {operation: 'Query, GetItem', data: 'tasks by userId, optional status filter', description: 'List and retrieve tasks'}]->(tblTasks)
CREATE (lt)-[:WRITES_TO {operation: 'PutItem, UpdateItem, DeleteItem', data: 'task CRUD', description: 'Create, update, delete tasks with status tracking'}]->(tblTasks)
CREATE (lt)-[:CREATES_SCHEDULE {api: 'scheduler:CreateSchedule', data: 'cron expression, target Lambda ARN, payload', description: 'Creates EventBridge schedule when task has dueDate/recurrence'}]->(scheduler)
CREATE (lt)-[:DELETES_SCHEDULE {api: 'scheduler:DeleteSchedule', description: 'Removes EventBridge schedule when task is deleted or completed'}]->(scheduler)

// --- api-documents → S3 + DynamoDB ---
MATCH (ld:Lambda {name: 'api-documents'}), (s3Docs:Bucket {purpose: 'document-storage'}), (tblDocs:Table {name: 'documents'})
CREATE (ld)-[:WRITES_TO {operation: 'GeneratePresignedUrl (PUT)', expiry: '1 hour', description: 'Creates time-limited S3 upload URL for browser direct upload'}]->(s3Docs)
CREATE (ld)-[:READS_FROM {operation: 'ListObjects', description: 'List user documents from S3'}]->(s3Docs)
CREATE (ld)-[:WRITES_TO {operation: 'DeleteObject', description: 'Delete document from S3'}]->(s3Docs)
CREATE (ld)-[:READS_FROM {operation: 'Query', description: 'List documents with indexing status'}]->(tblDocs)
CREATE (ld)-[:WRITES_TO {operation: 'PutItem, DeleteItem', description: 'Track document metadata and status'}]->(tblDocs)

// --- api-users → DynamoDB ---
MATCH (lu:Lambda {name: 'api-users'}), (tblConv:Table {name: 'conversations'})
CREATE (lu)-[:READS_FROM {operation: 'GetItem (SK=preferences)', description: 'Load user preferences from conversations table'}]->(tblConv)
CREATE (lu)-[:WRITES_TO {operation: 'PutItem (SK=preferences)', description: 'Save user preferences (model, KB toggle, history limit)'}]->(tblConv)

// --- Document Upload Pipeline (S3 → SQS → Lambda → KB) ---
MATCH (s3Docs:Bucket {purpose: 'document-storage'}), (sqs:Queue {name: 'doc-processing'}), (dlq:Queue {name: 'doc-processing-dlq'}), (kbSync:Lambda {name: 'kb-sync'}), (kb:KnowledgeBase), (tblDocs:Table {name: 'documents'})
CREATE (s3Docs)-[:TRIGGERS {event: 's3:ObjectCreated:*', prefix: 'documents/', description: 'S3 event notification fires when new document uploaded'}]->(sqs)
CREATE (sqs)-[:TRIGGERS {batchSize: 10, description: 'Lambda event source mapping polls SQS queue'}]->(kbSync)
CREATE (sqs)-[:FORWARDS_TO {condition: 'maxReceiveCount exceeded (3)', description: 'Failed messages sent to dead letter queue after 3 attempts'}]->(dlq)
CREATE (kbSync)-[:INDEXES_INTO {api: 'bedrock-agent:StartIngestionJob', description: 'Triggers async document ingestion — parse, chunk, embed, index'}]->(kb)
CREATE (kbSync)-[:WRITES_TO {operation: 'UpdateItem', data: 'status=indexing', description: 'Update document status during ingestion'}]->(tblDocs)

// --- Knowledge Base → Embeddings Model ---
MATCH (kb:KnowledgeBase), (titanEmbed:Model {purpose: 'embeddings'})
CREATE (kb)-[:USES_MODEL {purpose: 'embedding generation', description: 'Titan Embed V2 generates 1024-dim vectors during document ingestion'}]->(titanEmbed)

// --- Task Execution Pipeline (Scheduler → Lambda → Bedrock + SES) ---
MATCH (scheduler:Scheduler), (executor:Lambda {name: 'task-executor'}), (tblTasks:Table {name: 'tasks'}), (novaMicro:Model {purpose: 'primary-chat'}), (ses:Email)
CREATE (scheduler)-[:TRIGGERS {event: 'scheduled time reached', payload: 'taskId, userId', description: 'EventBridge invokes Lambda at the configured schedule'}]->(executor)
CREATE (executor)-[:READS_FROM {operation: 'GetItem', data: 'task details + actions', description: 'Load task definition to determine what actions to execute'}]->(tblTasks)
CREATE (executor)-[:WRITES_TO {operation: 'UpdateItem', data: 'status, lastRunAt', description: 'Update task status after execution (completed/failed, timestamp)'}]->(tblTasks)
CREATE (executor)-[:GENERATES_WITH {api: 'bedrock-runtime:Converse', condition: 'action has prompt', description: 'Uses LLM to generate email body content from user prompt'}]->(novaMicro)
CREATE (executor)-[:SENDS_VIA {api: 'ses:SendEmail', data: 'to, subject, htmlBody', description: 'Sends email notification or reminder to user'}]->(ses)

// --- Logging ---
MATCH (cw:Logging),
      (l4:Lambda {name: 'chat-message'}), (l9:Lambda {name: 'task-executor'}),
      (l10:Lambda {name: 'kb-sync'}), (l1:Lambda {name: 'authorizer'})
CREATE (l4)-[:LOGS_TO {logGroup: '/aws/lambda/personal-assistant-dev-chat-message', description: 'Structured JSON logs for chat orchestration'}]->(cw)
CREATE (l9)-[:LOGS_TO {logGroup: '/aws/lambda/personal-assistant-dev-task-executor', description: 'Task execution logs'}]->(cw)
CREATE (l10)-[:LOGS_TO {logGroup: '/aws/lambda/personal-assistant-dev-kb-sync', description: 'Document ingestion logs'}]->(cw)
CREATE (l1)-[:LOGS_TO {logGroup: '/aws/lambda/personal-assistant-dev-authorizer', description: 'JWT validation logs'}]->(cw)


// ============================================================================
// 3. WORKFLOW PARTICIPATION (PART_OF relationships)
// ============================================================================

// --- Chat Flow ---
MATCH (wf:Workflow {name: 'Chat Flow'}),
      (user:User), (wsApi:API {protocol: 'WebSocket'}), (auth:Lambda {name: 'authorizer'}),
      (cc:Lambda {name: 'chat-connect'}), (cm:Lambda {name: 'chat-message'}),
      (cd:Lambda {name: 'chat-disconnect'}),
      (tblConn:Table {name: 'connections'}), (tblConv:Table {name: 'conversations'}),
      (tblMsg:Table {name: 'messages'}), (novaMicro:Model {purpose: 'primary-chat'}),
      (cognito:Auth)
CREATE (user)-[:PART_OF {role: 'initiator', step: 1, description: 'Sends chat message via WebSocket'}]->(wf)
CREATE (cognito)-[:PART_OF {role: 'authenticator', step: 2, description: 'Issues JWT for WebSocket auth'}]->(wf)
CREATE (wsApi)-[:PART_OF {role: 'transport', step: 3, description: 'WebSocket bidirectional channel'}]->(wf)
CREATE (auth)-[:PART_OF {role: 'gatekeeper', step: 4, description: 'Validates JWT on $connect'}]->(wf)
CREATE (cc)-[:PART_OF {role: 'connection-manager', step: 5, description: 'Registers connection→user mapping'}]->(wf)
CREATE (cm)-[:PART_OF {role: 'orchestrator', step: 6, description: 'Core logic: history + LLM + stream'}]->(wf)
CREATE (tblConn)-[:PART_OF {role: 'connection-store', step: 7, description: 'Lookup user from connection ID'}]->(wf)
CREATE (tblConv)-[:PART_OF {role: 'conversation-store', step: 8, description: 'Create/load conversation metadata'}]->(wf)
CREATE (tblMsg)-[:PART_OF {role: 'message-store', step: 9, description: 'Save messages + load history'}]->(wf)
CREATE (novaMicro)-[:PART_OF {role: 'llm', step: 10, description: 'Generate response via ConverseStream'}]->(wf)

// --- RAG Flow ---
MATCH (wf:Workflow {name: 'RAG Flow'}),
      (cm:Lambda {name: 'chat-message'}), (kb:KnowledgeBase),
      (novaLite:Model {purpose: 'rag-chat'}), (titanEmbed:Model {purpose: 'embeddings'}),
      (s3Docs:Bucket {purpose: 'document-storage'})
CREATE (cm)-[:PART_OF {role: 'orchestrator', step: 1, description: 'Checks useKnowledgeBase flag, calls Retrieve API'}]->(wf)
CREATE (kb)-[:PART_OF {role: 'vector-search', step: 2, description: 'Returns top-K relevant document chunks'}]->(wf)
CREATE (titanEmbed)-[:PART_OF {role: 'query-embedder', step: 3, description: 'Embeds query for vector similarity search'}]->(wf)
CREATE (s3Docs)-[:PART_OF {role: 'document-source', step: 4, description: 'Source documents stored in S3'}]->(wf)
CREATE (novaLite)-[:PART_OF {role: 'llm', step: 5, description: 'Generates grounded response with injected context'}]->(wf)

// --- Document Upload Flow ---
MATCH (wf:Workflow {name: 'Document Upload Flow'}),
      (user:User), (restApi:API {protocol: 'HTTPS REST'}),
      (ld:Lambda {name: 'api-documents'}), (s3Docs:Bucket {purpose: 'document-storage'}),
      (sqs:Queue {name: 'doc-processing'}), (dlq:Queue {name: 'doc-processing-dlq'}),
      (kbSync:Lambda {name: 'kb-sync'}), (kb:KnowledgeBase),
      (tblDocs:Table {name: 'documents'})
CREATE (user)-[:PART_OF {role: 'uploader', step: 1, description: 'Requests presigned URL, uploads file'}]->(wf)
CREATE (restApi)-[:PART_OF {role: 'api', step: 2, description: 'Routes presigned URL request'}]->(wf)
CREATE (ld)-[:PART_OF {role: 'url-generator', step: 3, description: 'Generates S3 presigned PUT URL'}]->(wf)
CREATE (s3Docs)-[:PART_OF {role: 'storage', step: 4, description: 'Receives direct upload from browser'}]->(wf)
CREATE (sqs)-[:PART_OF {role: 'event-buffer', step: 5, description: 'Queues S3 event notifications'}]->(wf)
CREATE (dlq)-[:PART_OF {role: 'error-handler', step: 6, description: 'Catches failed processing attempts'}]->(wf)
CREATE (kbSync)-[:PART_OF {role: 'ingestion-trigger', step: 7, description: 'Starts Bedrock ingestion job'}]->(wf)
CREATE (kb)-[:PART_OF {role: 'indexer', step: 8, description: 'Parses, chunks, embeds, indexes document'}]->(wf)
CREATE (tblDocs)-[:PART_OF {role: 'status-tracker', step: 9, description: 'Tracks document processing status'}]->(wf)

// --- Task Scheduling Flow ---
MATCH (wf:Workflow {name: 'Task Scheduling Flow'}),
      (user:User), (restApi:API {protocol: 'HTTPS REST'}),
      (lt:Lambda {name: 'api-tasks'}), (tblTasks:Table {name: 'tasks'}),
      (scheduler:Scheduler), (executor:Lambda {name: 'task-executor'}),
      (novaMicro:Model {purpose: 'primary-chat'}), (ses:Email)
CREATE (user)-[:PART_OF {role: 'creator', step: 1, description: 'Creates task with actions and schedule'}]->(wf)
CREATE (restApi)-[:PART_OF {role: 'api', step: 2, description: 'Routes task CRUD requests'}]->(wf)
CREATE (lt)-[:PART_OF {role: 'task-manager', step: 3, description: 'Saves task + creates schedule'}]->(wf)
CREATE (tblTasks)-[:PART_OF {role: 'task-store', step: 4, description: 'Persists task data and status'}]->(wf)
CREATE (scheduler)-[:PART_OF {role: 'scheduler', step: 5, description: 'Triggers at configured time'}]->(wf)
CREATE (executor)-[:PART_OF {role: 'executor', step: 6, description: 'Runs task actions'}]->(wf)
CREATE (novaMicro)-[:PART_OF {role: 'content-generator', step: 7, description: 'Generates email content from prompt'}]->(wf)
CREATE (ses)-[:PART_OF {role: 'email-sender', step: 8, description: 'Delivers email to recipient'}]->(wf)


// ============================================================================
// 4. EXAMPLE QUERIES — Architecture Exploration
// ============================================================================

// ----- Query 1: What does chat-message Lambda depend on? -----
// MATCH (cm:Lambda {name: 'chat-message'})-[r]->(target)
// RETURN cm.name AS source, type(r) AS relationship, r.description AS description,
//        labels(target)[0] AS targetType, target.name AS targetName
// ORDER BY type(r);

// ----- Query 2: What components are in the Document Upload Flow? -----
// MATCH (component)-[r:PART_OF]->(wf:Workflow {name: 'Document Upload Flow'})
// RETURN component.name AS component, labels(component)[0] AS type,
//        r.role AS role, r.step AS step, r.description AS description
// ORDER BY r.step;

// ----- Query 3: Which Lambdas write to DynamoDB? -----
// MATCH (lambda:Lambda)-[r:WRITES_TO]->(table:Table)
// RETURN lambda.name AS lambda, table.name AS table,
//        r.operation AS operation, r.description AS description
// ORDER BY lambda.name, table.name;

// ----- Query 4: What triggers the task-executor Lambda? -----
// MATCH (source)-[r]->(executor:Lambda {name: 'task-executor'})
// RETURN source.name AS source, labels(source)[0] AS sourceType,
//        type(r) AS relationship, r.description AS description;

// ----- Query 5: Trace the full path of a chat message (multi-hop) -----
// MATCH path = (user:User)-[:CONNECTS_VIA]->(:API {protocol: 'WebSocket'})
//              -[:ROUTES_TO]->(:Lambda {name: 'chat-message'})
//              -[:STREAMS_FROM]->(:Model)
// RETURN [n IN nodes(path) | n.name] AS pathNodes,
//        [r IN relationships(path) | type(r)] AS pathRelationships;

// ----- Query 6: Show all relationships for a specific service -----
// MATCH (n {name: 'chat-message'})-[r]-(connected)
// RETURN n.name AS node, type(r) AS relationship,
//        CASE WHEN startNode(r) = n THEN '-->' ELSE '<--' END AS direction,
//        connected.name AS connectedTo, r.description AS description;

// ----- Query 7: Which Lambdas have the highest timeout? -----
// MATCH (l:Lambda)
// RETURN l.name AS lambda, l.timeout AS timeoutSec, l.memoryMB AS memoryMB,
//        l.role AS iamRole, l.description AS description
// ORDER BY l.timeout DESC;

// ----- Query 8: Find all async/event-driven relationships -----
// MATCH (source)-[r:TRIGGERS|FORWARDS_TO|INDEXES_INTO]->(target)
// RETURN source.name AS source, type(r) AS relationship,
//        target.name AS target, r.description AS description;

// ----- Query 9: What IAM actions does each Lambda need? -----
// MATCH (l:Lambda)-[r]->(target)
// WHERE r.api IS NOT NULL OR r.operation IS NOT NULL
// RETURN l.name AS lambda, l.role AS iamRole,
//        type(r) AS action, coalesce(r.api, r.operation) AS permission,
//        target.name AS resource
// ORDER BY l.name;

// ----- Query 10: Show the complete architecture graph -----
// MATCH (n)-[r]->(m)
// WHERE NOT n:Workflow AND NOT m:Workflow
// RETURN n, r, m;

// ----- Query 11: Show a specific workflow as a subgraph -----
// MATCH (component)-[r:PART_OF]->(wf:Workflow {name: 'Chat Flow'})
// WITH component ORDER BY r.step
// MATCH (component)-[rel]-(other)
// WHERE NOT other:Workflow
// RETURN component, rel, other;

// ----- Query 12: Find components not part of any workflow (potential gaps) -----
// MATCH (n)
// WHERE NOT (n)-[:PART_OF]->(:Workflow) AND NOT n:Workflow AND NOT n:Logging
// RETURN labels(n)[0] AS type, n.name AS name, n.description AS description;

// ----- Query 13: Count nodes and relationships by type -----
// CALL {
//   MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count
// }
// RETURN label, count ORDER BY count DESC;

// ----- Query 14: Dependency depth — how many hops from User to each component? -----
// MATCH path = shortestPath((user:User)-[*]-(target))
// WHERE target <> user AND NOT target:Workflow
// RETURN target.name AS component, labels(target)[0] AS type,
//        length(path) AS hops
// ORDER BY hops;
