# Installation and Deployment Guide

## Prerequisites

Before beginning the installation process, ensure your environment meets the following requirements:

- **AWS Account**: With permissions to provision infrastructure and Amazon Bedrock models enabled in your target region.
- **AWS CLI**: Version 2 or higher, fully configured with your account credentials.
- **AWS CDK CLI**: Version 2.1128 or higher.
- **Python**: Version 3.12 or higher.
- **Node.js**: Version 22 or higher.
- **Docker**: Installed with `buildx` support. Note that building the backend container requires ARM64 support. If you are on an x86 host, you must enable ARM64 builds (e.g., via QEMU).

## 1. Environment Preparation

Start by setting up your local Python environment and installing the required dependencies for the infrastructure deployment.

1. Navigate to the root directory of the repository.
2. Create and activate a Python virtual environment to keep dependencies isolated.
3. Install all required Python packages for the deployment scripts and infrastructure definitions.

## 2. Frontend Build

Before deploying the infrastructure, the frontend application must be built so its static assets can be uploaded to the cloud.

1. Navigate to the frontend application directory.
2. Install the Node.js dependencies using a clean install command.
3. Run the build script to generate the production-ready assets.

## 3. AWS CDK Bootstrapping

If this is your first time deploying to your AWS account, you must bootstrap the environment. Because the platform uses edge security features (like a Web Application Firewall for the content delivery network), bootstrapping is required in **both** your primary deployment region and the global edge region (`us-east-1`).

Ensure you use the designated qualifier when bootstrapping to avoid conflicts with other CDK applications in your account.

## 4. Configuration Pack Selection

The platform operates using configuration packs that define the branding, AI behavior, taxonomy, and integration settings for a specific deployment.

You can choose between pre-bundled packs:
- **Minimal Demo**: For a fast, chat-only experience without complex external integrations.
- **Full Demo**: For a complete experience including mock CRM, mock profile, and order integrations.

Copy the chosen template to create a unique configuration for your deployment and adjust any necessary settings, such as administrative passwords or third-party API keys, in the environment secrets file.

## 5. Validation and Deployment

Once your configuration is ready, you can validate and deploy the stack.

1. **Validate**: Run the validation script against your chosen configuration pack to ensure all schemas (like the ticket taxonomy) are correct.
2. **Deploy**: Execute the deployment script. This process will orchestrate the deployment of all necessary cloud components in the correct order:
   - Foundational Networking and Databases
   - Authentication Services
   - AI and Knowledge Bases
   - Compute Resources and APIs
   - Edge Security
   - Frontend Hosting

The deployment script will also handle uploading your specific configuration pack to the newly created secure storage bucket.

*Note: The initial deployment may take 30-60 minutes, primarily due to the building of backend container images and the provisioning of vector databases.*

## 6. Post-Deployment Steps

After a successful deployment, check your infrastructure deployment outputs to capture important details:
- The public URL for the frontend application.
- Administrative login credentials.
- Backend API endpoints.

To verify the installation:
1. Access the web interface using the provided public URL and sign in with the admin credentials.
2. Upload sample knowledge base documents to the designated secure storage bucket.
3. Wait for the background ingestion process to complete, then initiate a chat session to test the AI's capabilities.
