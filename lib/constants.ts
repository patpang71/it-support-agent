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
  GITHUB_OWNER: 'patpang71',
  GITHUB_REPO: 'it-support-agent',
  GITHUB_BRANCH: 'main',

  // GitHub CodeStar connection ARN (create via AWS Console > CodePipeline > Connections)
  //GITHUB_CONNECTION_ARN: 'arn:aws:codestar-connections:us-west-2:698719916932:connection/20935eda-fbb8-4a57-b734-dd7461755619',
  GITHUB_CONNECTION_ARN: 'arn:aws:codeconnections:us-west-2:698719916932:connection/20935eda-fbb8-4a57-b734-dd7461755619',

  // Bedrock
  BEDROCK_MODEL_ID: 'us.amazon.nova-lite-v1:0',
};
