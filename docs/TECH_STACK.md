# Technology Stack

## 1. Confirmed stack direction

  -----------------------------------------------------------------------
  Layer             Technology        Responsibility    Status
  ----------------- ----------------- ----------------- -----------------
  Frontend          React             User interface    Confirmed

  Language          TypeScript        Frontend type     Confirmed
                                      safety            

  Styling           Tailwind CSS      Responsive        Confirmed
                                      styling           

  Frontend hosting  AWS Amplify       Build and host    Confirmed
                                      frontend          

  Authentication    Amazon Cognito    User              Confirmed
                                      authentication    

  API gateway       Amazon API        Public backend    Confirmed
                    Gateway           API entry         

  Backend framework Python + FastAPI  REST API and      Confirmed
                                      application       
                                      services          

  Compute           AWS Lambda        Backend execution Confirmed

  Database          Amazon DynamoDB   Persistent        Confirmed
                                      application data  

  Infrastructure as AWS SAM           Repeatable AWS    Confirmed
  code                                deployment        

  Testing           Pytest            Backend and       Confirmed
                                      integration tests 

  Assignment engine Python module     Mathematical      Integration
                                      matching and      contract pending
                                      recovery          

  -----------------------------------------------------------------------

## 2. Supporting implementation choices --- not yet locked

These are recommendations, not confirmed decisions:

-   Pydantic models for request/response validation.
-   Mangum or an equivalent ASGI adapter for FastAPI on Lambda.
-   boto3 for AWS service access in infrastructure adapters.
-   A repository/service pattern to isolate persistence.
-   Hypothesis for property-based testing.
-   Docker for portable local/backend execution.
-   Ruff or equivalent for linting/formatting.
-   A static frontend build rather than server-side rendering, unless
    the UX later requires SSR.

Do not add all optional tools automatically. Select only what improves
the MVP.

## 3. Assignment algorithm library

The exact engine implementation/library is not specified in this product
context. Candidates previously discussed include graph matching
libraries and optimization solvers, but no library is locked here.

The backend must integrate with the engine through a stable adapter
contract. It must not reimplement or duplicate the algorithm.

## 4. AWS service responsibilities

### Amplify

Frontend hosting and build/deploy integration.

### Cognito

Authentication. Backend must validate tokens and use the authenticated
`sub` claim as the stable user identity.

### Lambda

Runs the FastAPI application and domain orchestration. Keep functions
small enough for reliable packaging and deployment.

### DynamoDB

Stores application state using a multi-table design. Use conditional
writes/version checks for draw/recovery concurrency. Exact tables,
keys, and indexes remain open.

### API Gateway

Routes authenticated HTTP requests to Lambda using API Gateway HTTP API.

### AWS SAM

Defines deployable AWS infrastructure as code. Keep environment-specific
parameters outside business logic.

## 5. Versioning

No exact runtime or package versions are locked. At project scaffold
time: - Select supported Python and Node.js LTS/runtime versions. - Pin
dependencies. - Record versions in lockfiles. - Verify that the chosen
Python runtime, FastAPI adapter, and matching-engine dependencies are
compatible with Lambda. - Do not claim reproducibility without committed
lockfiles.
