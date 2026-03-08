import * as path from 'path';
import * as cdk from 'aws-cdk-lib';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as apigateway from 'aws-cdk-lib/aws-apigateway';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as logs from 'aws-cdk-lib/aws-logs';
import { Construct } from 'constructs';
import { Constants } from './constants';

export class MyServiceStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // --- Lambda Function ---
    const itSupportLambda = new lambda.Function(this, 'ItSupportLambda', {
      functionName: Constants.LAMBDA_FUNCTION_NAME,
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: Constants.LAMBDA_HANDLER,
      code: lambda.Code.fromAsset(
        path.join(__dirname, '../lambdas/it-support-lambda'),
        {
          bundling: {
            image: lambda.Runtime.PYTHON_3_12.bundlingImage,
            command: [
              'bash',
              '-c',
              'pip install -r requirements.txt -t /asset-output && cp -au . /asset-output',
            ],
          },
        }
      ),
      timeout: cdk.Duration.seconds(Constants.LAMBDA_TIMEOUT_SECONDS),
      memorySize: Constants.LAMBDA_MEMORY_MB,
      environment: {
        BEDROCK_MODEL_ID: Constants.BEDROCK_MODEL_ID,
        POWERTOOLS_SERVICE_NAME: Constants.APP_NAME,
      },
      logRetention: logs.RetentionDays.ONE_WEEK,
    });

    // Grant Bedrock permissions to the Lambda role
    itSupportLambda.addToRolePolicy(
      new iam.PolicyStatement({
        sid: 'BedrockInvokeModel',
        effect: iam.Effect.ALLOW,
        actions: ['bedrock:InvokeModel'],
        resources: [
          `arn:aws:bedrock:${this.region}:${this.account}:inference-profile/${Constants.BEDROCK_MODEL_ID}`,
          `arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0`,
        ],
      })
    );

    // --- API Gateway ---
    const logGroup = new logs.LogGroup(this, 'ApiGatewayAccessLogs', {
      logGroupName: `/aws/apigateway/${Constants.API_GATEWAY_NAME}`,
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const api = new apigateway.RestApi(this, 'ItSupportApi', {
      restApiName: Constants.API_GATEWAY_NAME,
      description: 'IT Support Agent API - routes requests to the IT support Lambda',
      deployOptions: {
        stageName: Constants.API_STAGE_NAME,
        accessLogDestination: new apigateway.LogGroupLogDestination(logGroup),
        accessLogFormat: apigateway.AccessLogFormat.jsonWithStandardFields(),
        loggingLevel: apigateway.MethodLoggingLevel.INFO,
        dataTraceEnabled: false,
        metricsEnabled: true,
      },
      defaultCorsPreflightOptions: {
        allowOrigins: apigateway.Cors.ALL_ORIGINS,
        allowMethods: ['POST', 'OPTIONS'],
        allowHeaders: ['Content-Type', 'Authorization'],
      },
    });

    // POST /support
    const supportResource = api.root.addResource(Constants.API_ENDPOINT_PATH);
    supportResource.addMethod(
      'POST',
      new apigateway.LambdaIntegration(itSupportLambda, {
        requestTemplates: { 'application/json': '{ "statusCode": "200" }' },
      }),
      {
        requestModels: {
          'application/json': new apigateway.Model(this, 'SupportRequestModel', {
            restApi: api,
            contentType: 'application/json',
            description: 'IT Support request payload',
            schema: {
              type: apigateway.JsonSchemaType.OBJECT,
              properties: {
                message: {
                  type: apigateway.JsonSchemaType.STRING,
                  description: 'The IT support issue description',
                },
              },
              required: ['message'],
            },
          }),
        },
      }
    );

    // --- Outputs ---
    new cdk.CfnOutput(this, 'ApiEndpoint', {
      value: `${api.url}${Constants.API_ENDPOINT_PATH}`,
      description: 'IT Support API POST endpoint',
      exportName: `${Constants.APP_NAME}-ApiEndpoint`,
    });

    new cdk.CfnOutput(this, 'LambdaFunctionName', {
      value: itSupportLambda.functionName,
      description: 'IT Support Lambda function name',
      exportName: `${Constants.APP_NAME}-LambdaFunctionName`,
    });
  }
}
