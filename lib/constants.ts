export const Constants = {
  // Application
  APP_NAME: 'ItSupportAgent',
  STACK_NAME: 'ItSupportStack',
  PIPELINE_STACK_NAME: 'ItSupportPipelineStack',

  // Lambda
  LAMBDA_FUNCTION_NAME: 'it-support-lambda',
  LAMBDA_HANDLER: 'app.lambda_handler',
  LAMBDA_TIMEOUT_SECONDS: 300,
  LAMBDA_MEMORY_MB: 512,

  // API Gateway
  API_GATEWAY_NAME: 'it-support-api',
  API_STAGE_NAME: 'prod',
  API_ENDPOINT_PATH: 'support',

  // CodePipeline
  PIPELINE_NAME: 'it-support-pipeline',

  // GitHub source (update these with your repository details)
  GITHUB_OWNER: 'YOUR_GITHUB_OWNER',
  GITHUB_REPO: 'it-support-agent',
  GITHUB_BRANCH: 'main',

  // GitHub CodeStar connection ARN (create via AWS Console > CodePipeline > Connections)
  GITHUB_CONNECTION_ARN: 'arn:aws:codestar-connections:REGION:ACCOUNT_ID:connection/YOUR_CONNECTION_ID',

  // Bedrock
  BEDROCK_MODEL_ID: 'amazon.nova-lite-v1:0',
};
