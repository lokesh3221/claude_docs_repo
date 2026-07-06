# Local Development and Best Practices Guide

## Overview of Local Development Workflow

Developing for a complex, serverless cloud architecture requires a nuanced approach to local development. Because the platform relies heavily on managed cloud services (such as advanced AI models, managed authentication, and serverless API gateways), it is impractical and inefficient to run the entire architecture locally. 

Instead, the recommended workflow involves a hybrid approach:
1. Run the frontend user interface and the core backend AI agent locally on your machine.
2. Configure these local instances to connect to the managed cloud services deployed in a dedicated 'Development' sandbox environment.

This approach maximizes developer velocity—allowing for rapid iteration—while ensuring that the code interacts realistically with the target infrastructure.

## Frontend Local Development

The frontend application uses modern build tooling that provides exceptionally fast Hot Module Replacement (HMR). 

To develop the frontend locally:
1. **Configuration**: The frontend requires environment variables that are typically injected during the infrastructure deployment. For local development, you must populate your local environment configuration with the values output from your sandbox cloud deployment (such as authentication pool IDs and API endpoints). Scripts are provided to help extract these securely from your deployed environment.
2. **Starting the Server**: Once configured, you can start the local development server. This will launch the application (typically on a local port like `5173`). Any changes you make to the UI components will instantly reflect in the browser without requiring a full page reload, drastically speeding up UI development.

## Backend (Agent) Local Development

The core intelligence of the platform—the agent runtime—is built as a containerized Python application. While it runs as a serverless container in the cloud, you can run it directly as a standard Python application locally.

To develop the backend agent locally:
1. **Environment Setup**: Ensure your local terminal is authenticated with your cloud provider and has the necessary permissions to invoke the managed AI models and access secure storage.
2. **Local Execution**: You can start the backend application directly using Python. This will spin up a local server (typically on port `8080`) that you can send requests to for testing chat capabilities and tool invocations.
3. **Mock Integrations**: Because the agent interacts deeply with cloud services and potential third-party CRM systems, constantly hitting real endpoints can be slow or costly during rapid testing. It is highly recommended to utilize the built-in "mock" integration adapters during local development. These mock adapters simulate API responses (like creating a ticket or fetching a user profile) without making actual external network calls.

## Code Quality and Pre-commit Practices

Before pushing code changes, ensure you adhere to the project's quality standards:
- **Linting and Formatting**: Ensure all code is properly formatted according to the project's style guidelines.
- **Type Checking**: The backend utilizes static type checking. Always run the type checker locally to catch potential errors before they reach the continuous integration pipeline.
- **Validation**: If you have modified configuration packs (such as taxonomies or guardrails), use the provided validation scripts to ensure your YAML/JSON schemas are correct before attempting a deployment.
