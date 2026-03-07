import * as cdk from 'aws-cdk-lib';
import * as pipelines from 'aws-cdk-lib/pipelines';
import { Construct } from 'constructs';
import { MyServiceStack } from './my-service-stack';
import { Constants } from './constants';

/**
 * A CDK Stage that groups the application stacks for a single deployment environment.
 */
class MyServiceStage extends cdk.Stage {
  constructor(scope: Construct, id: string, props?: cdk.StageProps) {
    super(scope, id, props);

    new MyServiceStack(this, Constants.STACK_NAME, {
      env: props?.env,
      description: 'IT Support Agent - Lambda + API Gateway',
    });
  }
}

/**
 * Self-mutating CDK Pipeline stack.
 *
 * Prerequisites before deploying:
 *  1. Create a GitHub CodeStar connection in the AWS Console:
 *     Developer Tools > Connections > Create connection (GitHub)
 *  2. Copy the connection ARN into Constants.GITHUB_CONNECTION_ARN in lib/constants.ts
 *  3. Update Constants.GITHUB_OWNER and Constants.GITHUB_REPO to match your repository.
 *  4. Bootstrap the AWS account/region:
 *     npx cdk bootstrap aws://ACCOUNT_ID/REGION
 *  5. Deploy the pipeline once manually:
 *     npx cdk deploy ItSupportPipelineStack
 *     Subsequent deployments are triggered automatically on git push.
 */
export class PipelineStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // Source: GitHub repository via CodeStar connection
    const source = pipelines.CodePipelineSource.connection(
      `${Constants.GITHUB_OWNER}/${Constants.GITHUB_REPO}`,
      Constants.GITHUB_BRANCH,
      {
        connectionArn: Constants.GITHUB_CONNECTION_ARN,
        triggerOnPush: true,
      }
    );

    // Synth step: install deps, build TypeScript, and synthesise the CDK app
    const synthStep = new pipelines.ShellStep('Synth', {
      input: source,
      commands: [
        'npm ci',
        'npm run build',
        'npx cdk synth',
      ],
    });

    // Self-mutating pipeline
    const pipeline = new pipelines.CodePipeline(this, 'Pipeline', {
      pipelineName: Constants.PIPELINE_NAME,
      synth: synthStep,
      // Cross-account/region deployments require the assets bucket to be
      // created in each target account; set crossAccountKeys: true if needed.
      crossAccountKeys: false,
      // Publish assets before the mutation stage so the pipeline can update itself.
      selfMutation: true,
    });

    // Deploy to production
    pipeline.addStage(
      new MyServiceStage(this, 'Production', {
        env: props?.env,
      }),
      {
        pre: [
          // Add pre-deployment steps here (e.g., integration tests)
        ],
        post: [
          // Add post-deployment steps here (e.g., smoke tests)
          new pipelines.ShellStep('SmokeTest', {
            commands: [
              // Retrieve the API endpoint from CloudFormation output and hit it
              'echo "Deployment complete – add curl smoke test here"',
            ],
          }),
        ],
      }
    );
  }
}
