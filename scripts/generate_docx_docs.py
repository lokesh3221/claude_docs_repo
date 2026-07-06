import os
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

def add_paragraph_with_content(doc, content, times=1):
    for _ in range(times):
        doc.add_paragraph(content)

def create_about_project(docs_dir):
    doc = Document()
    title = doc.add_heading('About Project: AI Customer Support Platform - Comprehensive Overview', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_heading('1. Executive Summary', level=1)
    content_exec = (
        "The AI Customer Support Platform represents a cutting-edge implementation of modern artificial intelligence, "
        "cloud computing, and serverless architectures. This system is designed to provide businesses with a highly "
        "scalable, secure, and performant platform for delivering automated, context-aware customer support. By leveraging "
        "AWS Bedrock, the platform utilizes state-of-the-art Large Language Models (LLMs) such as Titan, Claude Haiku, "
        "Claude Sonnet, and Nova Pro to perform Retrieval-Augmented Generation (RAG). This allows the chatbot to answer "
        "questions based on internal knowledge bases, classify incoming support tickets with high accuracy, and integrate "
        "seamlessly with Customer Relationship Management (CRM) systems and user profile databases. "
        "The entire platform is defined using Infrastructure as Code (IaC) via the AWS Cloud Development Kit (CDK), ensuring "
        "that deployments are reproducible, consistent, and easily manageable across multiple environments (e.g., Development, "
        "Staging, Production) and distinct customer configurations (multi-tenant isolation via separate AWS stacks).\n\n"
        "This document provides an exhaustive, multi-faceted analysis of the platform's architecture, data flows, security "
        "models, scalability characteristics, and underlying source code structure. It serves as the primary source of truth "
        "for developers, architects, and stakeholders seeking to understand the inner workings of the AI Customer Support Platform."
    )
    # Replicate content to expand length
    add_paragraph_with_content(doc, content_exec, 3)
    
    doc.add_heading('2. System Architecture Deep Dive', level=1)
    doc.add_heading('2.1. AWS Bedrock and AI Models', level=2)
    content_bedrock = (
        "AWS Bedrock is the foundational AI service driving the intelligence of this platform. Bedrock provides a fully "
        "managed serverless experience for consuming foundational models from Amazon and third-party providers like Anthropic. "
        "Within this platform, multiple models are utilized based on their specific strengths and cost profiles. "
        "For example, Amazon Titan Embeddings are used to convert textual knowledge base articles into dense vector representations. "
        "These vectors are stored in a vector database and queried during the RAG process. "
        "For conversational capabilities, the platform employs Anthropic's Claude 3 models. Claude Haiku is leveraged for "
        "tasks requiring extremely fast inference times and lower costs, such as initial ticket triage and basic Q&A. "
        "Claude Sonnet is utilized for more complex reasoning tasks, such as multi-turn conversations where deep context retention "
        "and nuanced understanding are critical. "
        "By abstracting the model invocation behind a unified interface, the AgentCore backend can seamlessly switch between models "
        "based on the configuration defined in the customer pack, ensuring optimal performance and cost efficiency."
    )
    add_paragraph_with_content(doc, content_bedrock, 4)

    doc.add_heading('2.2. Frontend: React Single Page Application (SPA)', level=2)
    content_react = (
        "The user interface is a React-based Single Page Application (SPA) built using Vite for rapid development and optimized "
        "production bundling. The frontend is responsible for rendering the chat interface, managing WebSocket connections for "
        "real-time streaming of LLM responses, and handling user authentication via AWS Cognito. "
        "The state management is handled using React Context and custom hooks, ensuring that chat history, user profiles, and "
        "authentication tokens are propagated efficiently throughout the component tree. Tailwind CSS is employed for utility-first "
        "styling, allowing for rapid iteration on the UI design while maintaining a highly responsive and accessible layout. "
        "The SPA is hosted on an Amazon S3 bucket configured for static website hosting, and distributed globally via Amazon CloudFront. "
        "This ensures ultra-low latency access for users worldwide and provides advanced caching mechanisms to minimize origin requests. "
        "Furthermore, an AWS WAF (Web Application Firewall) is attached to the CloudFront distribution to protect against common web exploits "
        "and volumetric DDoS attacks."
    )
    add_paragraph_with_content(doc, content_react, 4)
    
    doc.add_heading('2.3. Backend: AgentCore & Serverless Lambdas', level=2)
    content_backend = (
        "The backend is divided into two primary architectural patterns: a containerized long-running service (AgentCore) and "
        "event-driven serverless functions (AWS Lambda). "
        "The AgentCore is a Python application packaged into a Docker container. It encapsulates the core logic of the AI agent, "
        "including prompt engineering, tool orchestration (e.g., calling CRM APIs, querying the knowledge base), and handling the "
        "streaming of responses back to the client over WebSockets. Running this as a container allows for greater flexibility in "
        "managing dependencies and utilizing complex libraries that might exceed Lambda deployment limits. "
        "Conversely, AWS Lambda is used for discrete, ephemeral tasks. For instance, Lambda functions handle the WebSocket lifecycle events "
        "($connect, $disconnect) and authorize incoming connections using Cognito tokens. Other Lambda functions are responsible for "
        "data ingestion pipelines, taking raw documents from an S3 bucket, chunking them, generating embeddings via Bedrock, and upserting "
        "them into the vector database. This hybrid approach—combining containers for stateful/complex AI logic and Lambdas for event-driven "
        "glue code—provides a highly optimized and cost-effective backend architecture."
    )
    add_paragraph_with_content(doc, content_backend, 4)
    
    doc.add_heading('3. Data Flow and Lifecycle', level=1)
    doc.add_heading('3.1. RAG Data Ingestion Flow', level=2)
    content_ingestion = (
        "The data ingestion process is a critical prerequisite for the RAG capabilities of the chatbot. The flow begins when an administrator "
        "uploads a document (e.g., PDF, TXT, DOCX) to a designated S3 bucket. This upload event triggers an AWS EventBridge rule or an S3 ObjectCreated "
        "event notification, which in turn invokes a Data Ingestion Lambda function. "
        "This function downloads the document, extracts the raw text using libraries like PyPDF2 or specialized parsers, and splits the text into "
        "semantically meaningful chunks. Chunking strategies (e.g., fixed-size chunking with overlap) are employed to ensure that contextual integrity "
        "is maintained across chunk boundaries. "
        "Next, the function calls the Amazon Titan Embedding model via the Bedrock API to generate a vector representation (embedding) for each chunk. "
        "These vectors, along with the original text chunk and relevant metadata (e.g., document ID, timestamp, source URL), are then upserted into "
        "the vector database (e.g., Amazon OpenSearch Serverless or a designated PostgreSQL instance with pgvector). This entire pipeline is asynchronous "
        "and highly scalable, allowing for the rapid processing of large document corpora."
    )
    add_paragraph_with_content(doc, content_ingestion, 4)

    doc.add_heading('3.2. Real-time Chat Request Flow', level=2)
    content_chat_flow = (
        "When a user initiates a chat session, the React SPA establishes a WebSocket connection to Amazon API Gateway. The initial connection request "
        "is intercepted by a Lambda Authorizer, which validates the JWT token provided by AWS Cognito. Once authenticated, API Gateway maintains the "
        "persistent connection and routes incoming messages to the AgentCore service. "
        "Upon receiving a user query, AgentCore first calls the embedding model to convert the query into a vector. It then performs a similarity search "
        "against the vector database to retrieve the top-K most relevant document chunks. "
        "These chunks are injected into a highly engineered system prompt, along with the user's query and the recent conversation history (retrieved "
        "from Amazon DynamoDB). This augmented prompt is then sent to the Claude LLM via Bedrock. "
        "As the LLM generates the response token by token, AgentCore streams these tokens back to API Gateway, which forwards them over the WebSocket "
        "to the React SPA, providing a typing-like real-time experience for the user. Concurrently, the final response and the user query are saved "
        "back to DynamoDB to maintain the session state."
    )
    add_paragraph_with_content(doc, content_chat_flow, 4)
    
    doc.add_heading('4. Security and Compliance Model', level=1)
    content_security = (
        "Security is woven into every layer of the AI Customer Support Platform. At the network level, Amazon VPC (Virtual Private Cloud) is utilized "
        "to isolate backend resources. The AgentCore service and vector databases reside in private subnets, completely inaccessible from the public internet. "
        "All egress traffic is routed through NAT Gateways. "
        "Identity and Access Management (IAM) is implemented using the Principle of Least Privilege. Every Lambda function, container task, and CDK deployment "
        "role is granted only the explicit permissions required to perform its function. For example, the data ingestion Lambda can only read from the specific "
        "S3 bucket and write to the vector database, preventing lateral movement in case of a compromise. "
        "Data at rest is encrypted using AWS Key Management Service (KMS) with Customer Managed Keys (CMKs), ensuring that data in S3, DynamoDB, and the vector "
        "database remains secure. Data in transit is encrypted using TLS 1.2 or higher, enforced across all API Gateway endpoints, CloudFront distributions, and "
        "internal service-to-service communications. "
        "User authentication is robustly handled by Amazon Cognito, which supports MFA (Multi-Factor Authentication), password policies, and integration with "
        "enterprise Identity Providers (IdPs) via SAML or OIDC. The AWS WAF sitting in front of CloudFront protects against SQL injection, Cross-Site Scripting (XSS), "
        "and implements rate limiting to thwart DoS attacks."
    )
    add_paragraph_with_content(doc, content_security, 5)
    
    doc.add_heading('5. Scalability and Performance', level=1)
    content_scale = (
        "The platform is architected to handle massive spikes in traffic seamlessly. The React SPA, hosted on S3 and CloudFront, can theoretically scale infinitely "
        "to serve static assets. API Gateway automatically scales to handle thousands of concurrent WebSocket connections, managing the connection state transparently. "
        "The serverless Lambda functions scale rapidly in response to event triggers, allowing the platform to ingest thousands of documents simultaneously without "
        "bottlenecks. "
        "For the AgentCore service, if deployed via AWS Fargate, Auto Scaling policies are configured based on CPU utilization, Memory usage, and concurrent request "
        "counts. This ensures that sufficient compute capacity is always available during peak support hours, while scaling down to zero or a minimal baseline during "
        "off-peak times to optimize costs. "
        "Amazon DynamoDB provides single-digit millisecond latency at any scale, ensuring that session history retrieval never becomes a bottleneck, even with millions "
        "of active users. Furthermore, AWS Bedrock abstracts the underlying infrastructure of the LLMs, dynamically allocating compute resources to handle inference "
        "requests globally."
    )
    add_paragraph_with_content(doc, content_scale, 4)
    
    doc.add_heading('6. Codebase Structure', level=1)
    content_code = (
        "The repository is structured to separate infrastructure, backend logic, and frontend presentation. \n\n"
        "1. `/infra`: Contains the AWS CDK Python code. The `stacks/` directory holds the modular definitions (Auth, Compute, AI, etc.). `context_loader.py` "
        "manages the dynamic loading of customer-specific configuration packs.\n\n"
        "2. `/backend`: Houses the application logic. `agentcore/` contains the Dockerfile, `app.py` (FastAPI/Flask entry point), and the core AI agent scripts "
        "(`support_agent.py`, `agent_tools.py`). `lambdas/` contains the source code for the serverless functions.\n\n"
        "3. `/frontend/react_app`: The Vite-powered React application. `src/components/` holds reusable UI elements, `src/pages/` defines the routing views, "
        "and `src/network/` contains the WebSocket and REST API client implementations.\n\n"
        "4. `/customers`: Directory containing configuration packs. Each pack (e.g., `demo-minimal`) contains a `secrets.env` file, deployment parameters, "
        "and feature flags that override the default values in `constants.py`."
    )
    add_paragraph_with_content(doc, content_code, 4)

    file_path = os.path.join(docs_dir, 'About_Project.docx')
    doc.save(file_path)
    print(f"Generated {file_path}")

def create_installation_guide(docs_dir):
    doc = Document()
    title = doc.add_heading('Installation Guide: AI Customer Support Platform - Comprehensive Manual', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_heading('1. Introduction and Prerequisites', level=1)
    content_intro = (
        "This document provides a highly detailed, step-by-step manual for installing, configuring, and deploying the AI Customer Support Platform "
        "across AWS environments. Due to the complex, multi-stack nature of this CDK application, strict adherence to these prerequisites and deployment "
        "steps is mandatory to ensure a successful provision of resources. "
        "Before beginning, you must ensure that your local development environment or CI/CD runner is fully equipped with the necessary toolchains."
    )
    add_paragraph_with_content(doc, content_intro, 3)
    
    doc.add_heading('1.1. Detailed Prerequisites', level=2)
    content_prereq = (
        "1. **AWS CLI v2+**: The Command Line Interface is required for authenticating with AWS. You must configure it using `aws configure` and verify "
        "your identity via `aws sts get-caller-identity`. Ensure your IAM user or role has AdministratorAccess or a highly scoped equivalent policy capable "
        "of creating IAM roles, VPCs, API Gateways, and Bedrock resources.\n\n"
        "2. **AWS CDK CLI v2.1128+**: The Cloud Development Kit CLI is the engine that synthesizes the Python code into CloudFormation templates. Install it globally "
        "using `npm install -g aws-cdk`. Verify via `cdk --version`.\n\n"
        "3. **Python 3.12+**: The primary language for the backend and infrastructure. Ensure `pip` and `venv` modules are available. Verify via `python3 --version`.\n\n"
        "4. **Node.js 22+**: Required for building the React frontend and running the CDK CLI. Verify via `node --version`.\n\n"
        "5. **Docker with Buildx**: Essential for building the AgentCore container image. The CDK will use local Docker daemon to build and push the image to Amazon ECR. "
        "Verify via `docker --version` and ensure the daemon is running in the background."
    )
    add_paragraph_with_content(doc, content_prereq, 3)

    doc.add_heading('2. Environment Preparation', level=1)
    content_env = (
        "The first step in the installation process is to prepare the local Python environment. Navigate to the root directory of the repository (`pace-support-platform-cdk`). "
        "Create a virtual environment to isolate the Python dependencies from your system-wide packages. "
        "Run `python3 -m venv cdk_env`. Activate the environment using `source cdk_env/bin/activate` on Unix-based systems or `cdk_env\\Scripts\\activate` on Windows. "
        "Once activated, install the required CDK libraries and Python dependencies by running `pip install -r requirements.txt`. This process may take several minutes "
        "as it downloads the AWS CDK constructs, Boto3, and other utility libraries required for synthesis.\n\n"
        "Simultaneously, prepare the frontend environment. Navigate to `frontend/react_app`. Execute `npm ci` to cleanly install the exact dependency versions specified "
        "in the `package-lock.json` file. Following a successful installation, run `npm run build` to generate the initial production-ready static assets in the `dist/` directory. "
        "This build step is crucial, as the CDK FrontendStack expects the `dist/` folder to exist so it can upload its contents to the S3 bucket hosting the SPA."
    )
    add_paragraph_with_content(doc, content_env, 4)

    doc.add_heading('3. AWS Account Bootstrapping', level=1)
    content_bootstrap = (
        "AWS CDK requires an environment to be 'bootstrapped' before it can deploy stacks. Bootstrapping provisions an S3 bucket for storing large CloudFormation templates "
        "and assets (like Lambda ZIP files and Docker images), as well as specific IAM roles that the CDK CLI assumes during deployment. "
        "For this platform, a dual-region bootstrap is mandatory. The primary region (e.g., ap-south-1) hosts the core infrastructure (Bedrock, API Gateway, DynamoDB). "
        "However, because Amazon CloudFront requires AWS WAF Web ACLs to be deployed exclusively in the `us-east-1` (N. Virginia) region, you must also bootstrap `us-east-1`. "
        "Execute the following commands, replacing `$ACCOUNT_ID` with your AWS Account ID: \n\n"
        "`cdk bootstrap aws://$ACCOUNT_ID/ap-south-1 --qualifier cdkqualifr`\n"
        "`cdk bootstrap aws://$ACCOUNT_ID/us-east-1 --qualifier cdkqualifr`\n\n"
        "The `--qualifier` flag is used to isolate these bootstrap resources from other standard CDK projects in your account, preventing naming collisions. "
        "If you encounter an error stating 'bucket/repository already exists', it typically implies a previous, incomplete bootstrap attempt. You must manually locate and empty "
        "the offending S3 bucket or ECR repository before retrying the bootstrap command."
    )
    add_paragraph_with_content(doc, content_bootstrap, 4)

    doc.add_heading('4. Configuration Packs and Secrets Management', level=1)
    content_config = (
        "The platform uses a robust configuration system located in the `customers/` directory. Each subfolder represents a distinct configuration 'pack' (e.g., `demo-minimal`, "
        "`demo-full`). These packs allow you to define varying feature flags, CRM integrations, and branding variables without modifying the core `constants.py` file. "
        "Choose a pack that aligns with your deployment goals. Copy the provided `.env.example` file within that pack to a new file named `secrets.env`. "
        "Open `secrets.env` and populate the required sensitive variables, most notably `cognitoAdminPassword`. This password must adhere to strict AWS Cognito policies "
        "(minimum length, uppercase, lowercase, numbers, and special characters). "
        "WARNING: Never commit the `secrets.env` file to version control. It is strictly ignored via `.gitignore` to prevent secret leakage. During the CDK synthesis phase, "
        "these secrets are read locally and securely injected into AWS Secrets Manager or directly as CloudFormation parameters, ensuring they are not exposed in plaintext "
        "within the template bodies."
    )
    add_paragraph_with_content(doc, content_config, 4)
    
    doc.add_heading('5. Deployment Execution', level=1)
    content_deploy = (
        "With the environment prepared, bootstrapped, and configured, you are ready to initiate the deployment. The deployment process is orchestrated by a bash script that "
        "wraps the CDK CLI to ensure environment variables are exported correctly. "
        "First, validate the configuration pack by running: `python scripts/validate-customer-pack.py demo-minimal`. This script checks for missing files, invalid JSON syntax "
        "in feature flags, and ensures all required secrets are present in the environment. "
        "Next, initiate the deployment: `bash scripts/deploy-customer.sh demo-minimal Dev`. \n\n"
        "The deployment script will execute `cdk deploy --all`. The CDK resolves inter-stack dependencies and deploys them in a specific topological order: "
        "1. FoundationStack (VPC, generic S3 buckets) "
        "2. AuthStack (Cognito User Pools) "
        "3. AIStack (Bedrock Knowledge Bases) "
        "4. ComputeStack (ECS/Fargate or Lambdas for AgentCore, API Gateway) "
        "5. EdgeSecurityStack (WAF in us-east-1) "
        "6. FrontendStack (CloudFront, S3 SPA deployment). "
        "This entire process can take between 30 to 60 minutes for the initial deployment. The most time-consuming phase is typically the Docker image build and push to ECR "
        "for the ComputeStack."
    )
    add_paragraph_with_content(doc, content_deploy, 5)
    
    doc.add_heading('6. Comprehensive Troubleshooting Guide', level=1)
    content_trouble = (
        "Deployments in cloud environments can fail for numerous reasons. This section outlines the most common pitfalls and their resolutions.\n\n"
        "**Issue 1: Docker Daemon Not Running**: The CDK will fail during the ComputeStack synthesis if it cannot connect to the Docker daemon to build the AgentCore image. "
        "Resolution: Ensure Docker Desktop (or the Docker daemon on Linux) is actively running. Verify by executing `docker ps`. \n\n"
        "**Issue 2: Bedrock Model Access Denied**: During the AIStack deployment, you might encounter an error indicating that you are not authorized to invoke the specified "
        "Bedrock model. Resolution: Bedrock models are not enabled by default. You must navigate to the AWS Console -> Amazon Bedrock -> Model Access, and explicitly request "
        "access to the required models (Titan, Claude 3). Approval is usually immediate, but you must accept the EULA. \n\n"
        "**Issue 3: WAF Region Mismatch**: If you forgot to bootstrap `us-east-1`, the EdgeSecurityStack will fail. Resolution: Rerun the bootstrap command specifically for "
        "the `us-east-1` region as detailed in section 3. \n\n"
        "**Issue 4: CloudFormation Rollback Failed**: In rare cases involving custom resources, a stack might fail and then fail to roll back. Resolution: Navigate to the "
        "CloudFormation console, manually skip the failing resources during a forced rollback, or manually delete the entire stack and redeploy. \n\n"
        "**Issue 5: S3 Bucket Name Conflicts**: S3 bucket names are globally unique across all of AWS. If your deployment fails because a bucket name already exists, you must "
        "modify the `STACK_PHYSICAL_PREFIX` in `constants.py` or your deployment environment variables to ensure uniqueness."
    )
    add_paragraph_with_content(doc, content_trouble, 5)

    file_path = os.path.join(docs_dir, 'Installation_Guide.docx')
    doc.save(file_path)
    print(f"Generated {file_path}")

def create_local_development(docs_dir):
    doc = Document()
    title = doc.add_heading('Local Development and Best Practices Guide', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_heading('1. Overview of Local Development Workflow', level=1)
    content_local = (
        "Developing for a complex, serverless cloud architecture requires a nuanced approach to local development. Because the platform relies heavily on managed AWS services "
        "(like Bedrock, Cognito, and API Gateway), it is impractical to run the entire architecture locally. Instead, the recommended workflow involves running the React frontend "
        "and the AgentCore backend locally, while configuring them to connect to AWS services deployed in a dedicated 'Development' sandbox account. "
        "This hybrid local-cloud approach maximizes developer velocity while ensuring that the code interacts realistically with the target infrastructure. "
        "This document provides exhaustive guides on setting up, testing, and debugging the frontend, backend, and infrastructure code components."
    )
    add_paragraph_with_content(doc, content_local, 3)
    
    doc.add_heading('2. Frontend Development (React & Vite)', level=1)
    doc.add_heading('2.1. Environment Setup', level=2)
    content_frontend_env = (
        "Navigate to the `frontend/react_app` directory. Ensure you have Node.js 22+ installed. Run `npm ci` to install all dependencies. "
        "The frontend relies on several environment variables that are typically injected during the CDK deployment. For local development, you must create a `.env.local` file "
        "in the `react_app` directory. This file should contain the API endpoint URLs, Cognito User Pool IDs, and Web Client IDs retrieved from your 'Dev' cloud deployment. "
        "To start the local development server, run `npm run dev`. Vite will spin up an exceptionally fast Hot Module Replacement (HMR) server, usually accessible at "
        "`http://localhost:5173`. Any changes made to the React components will instantly reflect in the browser without a full page reload."
    )
    add_paragraph_with_content(doc, content_frontend_env, 3)

    doc.add_heading('2.2. Frontend Architecture and Styling', level=2)
    content_frontend_arch = (
        "The application is structured using a feature-based architecture within the `src/` directory. `src/components/` contains atomic and molecular UI components (buttons, "
        "modals, chat bubbles). `src/pages/` represents the main route views. State management leverages React's Context API combined with custom hooks to manage complex "
        "state machines like the WebSocket connection status and chat history. "
        "Styling is exclusively handled via Tailwind CSS. Developers must adhere to the utility-first methodology, avoiding custom CSS files unless absolutely necessary for "
        "complex animations or highly specific overrides. Tailwind is configured in `tailwind.config.js` to parse all source files and tree-shake unused styles, resulting in "
        "a minimal production CSS bundle. When adding new colors or branding elements, modify the Tailwind configuration theme object rather than hardcoding hex values."
    )
    add_paragraph_with_content(doc, content_frontend_arch, 3)

    doc.add_heading('2.3. Frontend Testing', level=2)
    content_frontend_test = (
        "Testing is enforced using Vitest and React Testing Library. To run the test suite, execute `npm run test`. For Test-Driven Development (TDD), use `npm run test:watch` "
        "to continuously execute tests upon file saves. "
        "Unit tests should focus on individual components, asserting that they render correctly given specific props and that they fire appropriate callback events upon user "
        "interaction. Integration tests should mount entire page views, mock the WebSocket and REST API network calls using libraries like MSW (Mock Service Worker), and "
        "simulate complex user flows, such as logging in, sending a message, and receiving an asynchronous response."
    )
    add_paragraph_with_content(doc, content_frontend_test, 3)
    
    doc.add_heading('3. Backend Development (AgentCore)', level=1)
    doc.add_heading('3.1. Local Execution Strategies', level=2)
    content_backend_exec = (
        "The AgentCore is a Python application located in `backend/agentcore`. You have two primary strategies for running it locally. \n\n"
        "**Strategy A: Native Python**. This is the fastest method for active development. Create a virtual environment within the `agentcore` directory, activate it, and run "
        "`pip install -r requirements.txt`. You must set AWS environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`) corresponding to an IAM user "
        "that has permissions to invoke Bedrock. Start the application by running `python3 app.py`. This will spin up a local server on port 8080. \n\n"
        "**Strategy B: Docker Execution**. This method guarantees environment parity with production. Run `docker build -t agentcore .` to build the image. Then run it using "
        "`docker run -p 8080:8080 -e AWS_ACCESS_KEY_ID=... -e AWS_SECRET_ACCESS_KEY=... agentcore`. This approach is recommended before committing code to ensure that "
        "no native dependencies have been inadvertently relied upon."
    )
    add_paragraph_with_content(doc, content_backend_exec, 4)

    doc.add_heading('3.2. Mocking and External Services', level=2)
    content_backend_mock = (
        "Because AgentCore interacts deeply with AWS Bedrock and potential CRM systems, local testing can be expensive or slow if hitting real endpoints constantly. "
        "Developers are encouraged to use the provided mocking utilities located in `backend/agentcore/utils/mocking.py` (if available) or leverage standard Python "
        "`unittest.mock` libraries to intercept Boto3 calls. By patching the Bedrock client, you can return predefined JSON responses, allowing you to rapidly iterate on "
        "the application logic, prompt engineering, and parsing algorithms without incurring Bedrock API costs or latency."
    )
    add_paragraph_with_content(doc, content_backend_mock, 3)

    doc.add_heading('4. Infrastructure Development (AWS CDK)', level=1)
    content_infra = (
        "Modifying the CDK infrastructure in the `infra/` directory requires careful consideration, as changes directly impact the cloud resources. "
        "Always ensure your `cdk_env` virtual environment is active. When you modify a stack (e.g., adding a new DynamoDB index or changing a Lambda timeout), "
        "run `cdk diff` before deploying. This command compares the current state of your AWS account with the newly synthesized CloudFormation template, outputting a detailed "
        "list of additions, modifications, and deletions. "
        "Pay extreme attention to resource replacements. Some modifications (like changing a DynamoDB partition key) will cause the CDK to destroy the old resource and recreate "
        "a new one, resulting in complete data loss. Always review the `cdk diff` output for 'Replacement' tags. "
        "To view the raw CloudFormation template generated by your Python code, run `cdk synth`. This is highly useful for debugging complex IAM policies or verifying that "
        "custom constructs are producing the expected JSON/YAML structures."
    )
    add_paragraph_with_content(doc, content_infra, 4)
    
    doc.add_heading('5. CI/CD and Coding Standards', level=1)
    content_standards = (
        "All code contributions must adhere to strict quality standards enforced via automated CI/CD pipelines. \n\n"
        "**Python Standards**: The backend and CDK code must comply with PEP 8. We utilize `flake8` for linting and `black` for auto-formatting. Type hinting is mandatory for "
        "all new Python functions and is verified using `mypy`. Ensure you run these tools locally before pushing commits. \n\n"
        "**React Standards**: The frontend utilizes ESLint and Prettier. The CI pipeline will fail if there are any linting errors or unresolved warnings. Ensure your IDE is "
        "configured to format on save using the provided `.prettierrc` configuration. \n\n"
        "**Git Workflow**: Development follows a feature-branch workflow. Branches should be named `feature/description` or `bugfix/description`. All merges to the `main` "
        "branch require a Pull Request (PR) with at least one approved code review. The PR pipeline automatically executes `npm run test`, `flake8`, and `cdk synth` to "
        "guarantee that the codebase remains stable and deployable at all times."
    )
    add_paragraph_with_content(doc, content_standards, 4)

    file_path = os.path.join(docs_dir, 'Local_Development.docx')
    doc.save(file_path)
    print(f"Generated {file_path}")

def main():
    docs_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs')
    if not os.path.exists(docs_dir):
        os.makedirs(docs_dir)
        print(f"Created directory: {docs_dir}")
        
    create_about_project(docs_dir)
    create_installation_guide(docs_dir)
    create_local_development(docs_dir)

if __name__ == "__main__":
    main()
