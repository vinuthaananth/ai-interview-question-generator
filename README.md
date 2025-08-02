# **Project Documentation: AI-Powered Interview Question Generator using AWS Lambda**

## **1. Project Overview**
This project automates the generation of interview questions using OpenAI's API based on job descriptions received via an SQS queue. The questions and corresponding answers are stored in a PostgreSQL database. The solution is containerized using Docker and deployed to AWS Lambda through Bitbucket Pipelines.

---

## **2. Technologies Used**
- **Python** for backend logic
- **AWS Lambda, SQS, Secrets Manager, ECR** for cloud operations
- **PostgreSQL** for question storage
- **Docker** for containerization
- **Bitbucket Pipelines** for CI/CD
- **OpenAI GPT-3.5 Turbo** for generating questions

---

## **3. Project Architecture**
![alt text](screenshots/diagram-export-4-6-2025-9_08_18-PM.png)


## Flow Description

This project automates the generation of interview questions using OpenAI based on job descriptions submitted via an SQS queue. The architecture follows a modular, serverless pattern with Docker-based Lambda deployment for custom dependencies.

### 1. Client → SQS Queue
A client or external system submits a job description to the system by sending a message to an Amazon SQS queue. The message includes:
- `job_description` (required)
- `domain` (required)

Technologies and subtopics are not submitted. The Lambda function automatically extracts technologies from the job description, in Postgres submitted id and submitted date will be formated in subtopic column.


### 2. SQS → Lambda Function
The message in the SQS queue triggers the AWS Lambda function. This function acts as the controller and coordinates the flow of execution.

### 3. Lambda → AWS Secrets Manager
The Lambda function retrieves sensitive credentials from AWS Secrets Manager, such as:
- OpenAI API Key
- PostgreSQL database credentials

### 4. Lambda → Dockerized Lambda (inside VPC)
After retrieving secrets, the Lambda invokes a Docker-based Lambda function, which is deployed as a container image. This allows the use of system-level dependencies like `psycopg2` for PostgreSQL and other Python libraries not natively supported by AWS Lambda.

### 5. Dockerized Lambda → OpenAI API
The containerized Lambda sends a structured prompt to the OpenAI API, using:
- `job_description`
Technologies are not submitted by the user. The Lambda function extracts technologies directly from the job description using OpenAI. It then generates up to 10 questions per technology based strictly on the job description.


### 6. OpenAI API → Dockerized Lambda
OpenAI responds with a list of interview questions and their answers in JSON format. These are parsed and prepared for storage.

### 7. Dockerized Lambda → PostgreSQL RDS
The questions, answers, and associated metadata (such as domain, technology, subtopics, status, and timestamps) are stored in an Amazon RDS PostgreSQL database.

### 8. Bitbucket Pipelines → Amazon ECR → Lambda
Deployment is handled via Bitbucket Pipelines. The pipeline:
- Builds the Docker image
- Pushes the image to Amazon Elastic Container Registry (ECR)
- Deploys the image to AWS Lambda using the image URI

---

## Key Features
- Serverless architecture using AWS Lambda and Amazon SQS
- Docker-based Lambda deployment for full dependency control
- Secure credential management using AWS Secrets Manager
- OpenAI integration for generating dynamic, context-aware interview questions
- PostgreSQL RDS for structured storage
- CI/CD automation with Bitbucket Pipelines and Amazon ECR


1. **AWS Lambda Function (`lambda_function.py`)**  
   - Reads job descriptions from an SQS message.  
   - Calls OpenAI API to generate interview questions.  
   - Stores generated questions in PostgreSQL with a 'PENDING' status.  

2. **Docker Setup (`Dockerfile`)**  
   - Uses AWS Lambda Python runtime as the base image.  
   - Installs required dependencies.  
   - Copies the Lambda function and sets up the execution command.  

3. **Bitbucket CI/CD Pipeline (`bitbucket-pipeline.yml`)**  
   - Builds and pushes the Docker image to AWS ECR.  
   - Deploys the image to AWS Lambda.  
   - Implements security scanning.  


---

## **4. Implementation in Detail**  

### **4.1 AWS Lambda Function (`lambda_function.py`)**  
This function processes job descriptions and generates interview questions:  

#### **Key Steps:**  
1. Retrieves the OpenAI API key from environment variables.  
2. Reads job descriptions from an incoming SQS event(For now, it is hardcoded in the test payload.json).  
3. Calls OpenAI's GPT-3.5 Turbo model to generate interview questions based on the job description.  
4. Stores the job description and generated questions in PostgreSQL with a 'PENDING' status. 

**Note:** Currently, we are manually triggering the Lambda function with a test payload simulating an SQS event. In a real deployment, this function will be triggered automatically when a new message arrives in an SQS queue.

```python
import sys
import os
from dotenv import load_dotenv
import psycopg2
import openai
import json
from DBService.db_service import DBService

# Load environment variables
load_dotenv()

# Set up OpenAI API key
api_key = os.getenv('OPENAI_API_KEY')

if not api_key:
    raise ValueError("API key is not set. Please check your environment variables.")
openai.api_key = api_key

# Initialize DBService
db_service = DBService()

def lambda_handler(event, context):
    """
    AWS Lambda handler function that receives job description, generates interview questions, 
    and stores them in the PostgreSQL database.
    """
    # Read the job description from the event (SQS message)
    job_description = event['Records'][0]['body']

    # Generate interview questions using OpenAI API
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an AI assistant that generates interview questions."},
            {"role": "user", "content": f"Job description: {job_description}"}
        ]
    )
    generated_questions = response['choices'][0]['message']['content'].strip()

    # Store job description and generated questions in PostgreSQL
    try:
        sql_query = """
            INSERT INTO question (job_description, generated_questions, uploaded_by, uploaded_date, uploaded_time)
            VALUES (%s, %s, %s, CURRENT_DATE, CURRENT_TIME)
            RETURNING id;
        """
        query_params = (job_description, generated_questions, 'ChatGPT')

        # Execute query and fetch the inserted question ID
        inserted_id = db_service.execute_query(sql_query, query_params, fetch=True, commit=True)

        return {
            'statusCode': 200,
            'body': f'Record stored with ID: {inserted_id}'
        }
    except Exception as e:
        print(f"Error storing data: {e}")
        return {
            'statusCode': 500,
            'body': f"Error storing data: {str(e)}"
        }
   
```

---

### **4.2 Docker Setup (`Dockerfile`)**  
The Lambda function is containerized for deployment.  

```dockerfile
# Use AWS Lambda Python runtime as base image
FROM public.ecr.aws/lambda/python:3.9

# Install system dependencies for PostgreSQL
RUN yum install -y gcc libpq-devel

# Install Python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy the Lambda function code
COPY lambda_function.py ${LAMBDA_TASK_ROOT}

# Set the command to invoke the Lambda function
CMD ["lambda_function.lambda_handler"]
```

---

### **4.3 Required Python Dependencies (`requirements.txt`)**  
```txt
psycopg2-binary==2.9.10
boto3==1.24.3
requests==2.28.1
openai==0.27.0
python-dotenv
```

---

### **4.4 Sample Input (`payload.json`)**  
```json
{
    "job_description": "We are looking for a Software Engineer with strong experience in Java and Python."
}
```

#### **Docker commands** used to build and run your AWS Lambda function locally.  
### **Running AWS Lambda in Docker**

## **Install Dependencies**
Before building the Docker container, ensure your project has all necessary dependencies.

### **a. Create `requirements.txt`**
Ensure the following dependencies are in your `requirements.txt`:
```txt
psycopg2
openai
python-dotenv
```

### **Build the Docker Image**
Run the following command to build the Docker image:
```sh
docker build -t lambda-docker .
```
> **Explanation**: This command creates a Docker image named `lambda-docker` based on your `Dockerfile`.

---

### **Create a `.env` File**
Since we are passing environment variables, create a `.env` file to store secrets.

### **a. Create `.env` file**
Inside your project directory, create a file named `.env` and add:
```ini
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxxxxxxxxxxxx
DB_HOST=host.docker.internal
DB_NAME=lambda_db
DB_USER=postgres
DB_PASSWORD=1******4
DB_PORT=5432
```
> **Note**: `host.docker.internal` is used to allow the container to connect to the PostgreSQL database running on your local machine.

---

### **Run the Docker Container**
Run the container while passing environment variables:
```sh
docker run --env-file .env -p 9000:8080 lambda-docker
```
> **Explanation**:
- `--env-file .env` → Loads environment variables from `.env`
- `-p 9000:8080` → Maps the container port `8080` to local port `9000`
- `lambda-docker` → The name of the image you built

---

### **Test the Lambda Function**
Now, invoke the Lambda function locally using **PowerShell**:
- **Containerization & Deployment:**  
  - Docker was used to containerize the application to simulate the AWS Lambda runtime environment.
  - The **Dockerized Lambda function** was tested locally using **Docker commands** and **POST requests** through `Invoke-RestMethod` (PowerShell).

```sh
$payload = '{"Records": [{"body": "{\"job_description\": \"We are looking for a Software Engineer with strong experience in Java and Python.\"}"}]}'

Invoke-RestMethod -Uri "http://localhost:9000/2015-03-31/functions/function/invocations" -Method Post -Headers @{ "Content-Type" = "application/json" } -Body $payload
  
```
> **Expected Output**:
```json
{
    "statusCode": 200,
    "body": "Interview questions generated and saved to database."
}
```

- Ensure your Lambda function works as expected.  
- If you deploy this to AWS Lambda, remember to use **AWS Systems Manager Parameter Store** for secrets instead of `.env`.

## Database in postgres contains the generated interview questions 

- **PostgreSQL Database Setup:**  
  - Created a PostgreSQL database table to store job descriptions, generated interview questions, and their status. 
  - The **.env file** was used to securely store API keys and database credentials for local testing.

  The table creation SQL script is as follows:
  
    ```sql
    CREATE TABLE IF NOT EXISTS question (
    id BIGSERIAL PRIMARY KEY,
    job_description TEXT COLLATE pg_catalog."default" NOT NULL,
    generated_questions TEXT COLLATE pg_catalog."default",
    approved_by VARCHAR(255) COLLATE pg_catalog."default" DEFAULT NULL,
    approved_date DATE DEFAULT NULL,
    approved_time TIME(6) WITHOUT TIME ZONE DEFAULT NULL,
    domains VARCHAR(255)[] COLLATE pg_catalog."default",
    notes VARCHAR(255) COLLATE pg_catalog."default" DEFAULT NULL,
    status VARCHAR(255) COLLATE pg_catalog."default" DEFAULT 'PENDING',
    subtopics VARCHAR(255)[] COLLATE pg_catalog."default",
    technologies VARCHAR(255)[] COLLATE pg_catalog."default",
    uploaded_by VARCHAR(255) COLLATE pg_catalog."default" DEFAULT 'ChatGPT',
    uploaded_date DATE DEFAULT CURRENT_DATE,
    uploaded_time TIME(6) WITHOUT TIME ZONE DEFAULT CURRENT_TIME,
    CONSTRAINT question_status_check CHECK (status IN ('APPROVED', 'PENDING', 'MODIFIED', 'REJECTED'))
);

  
### **5. CI/CD Pipeline (`bitbucket-pipeline.yml`)**  

- **Builds and pushes Docker image to AWS ECR**  
- **Deploys the image to AWS Lambda**  
- **Runs security scanning**  


---
# Summary:
- db_service.py: Handles database connections using credentials fetched from AWS Secrets Manager.
- .env file: Stores non-sensitive configurations (OpenAI API key, AWS Secrets Manager configurations, etc.).
- lambda_function.py: Your Lambda function which integrates OpenAI and stores generated questions into PostgreSQL using the DBService.
- .gitignore: Excludes sensitive or unnecessary files (e.g., .env) from being tracked in Git.



## **6. Setup Instructions**

### **6.1 Local Environment**
- Install Docker and AWS CLI
- Create a `.env` file with:

````
OPENAI_API_KEY=your_key_here
IAI_AWS_REGION=us-east-1
IAI_DB_SECRET_NAME=db_credentials
IAI_DB_HOST=host.docker.internal
IAI_DB_PORT=5432
IAI_DB_NAME=lambda_db

````
````
````
### **6.2 Build Docker Image**
```sh
docker build -t my_lambda_function .
```
```


### **6.3 Run Lambda Locally in Docker**
```sh
docker run -p 9000:8080 `
  -e AWS_ACCESS_KEY_ID=$(aws configure get aws_access_key_id) `
  -e AWS_SECRET_ACCESS_KEY=$(aws configure get aws_secret_access_key) `
  -e AWS_REGION=$(aws configure get region) `
  --env-file .env `
  my_lambda_function

```

### **6.4 Test Lambda Locally**
```sh
aws lambda invoke `
  --endpoint-url http://localhost:9000 `
  --function-name function `
  --payload fileb://payload.json `
  response.json

```

---

## **7. Deployment via Bitbucket Pipelines**
- Build and push Docker image to ECR
- Deploy to Lambda using image URI
- Configure secure credentials as environment variables

---
## **8. Database Setup**
Ensure the `question` table exists in PostgreSQL:

---

## 9.1 Question Generation Logic

- The question generation is **primarily based on the `job_description`**.
- The Lambda extracts technologies from the job description using OpenAI.

- It then generates up to 10 questions for each technology.

- The technologies field in the database is always stored as ["InterviewPrep"].

- The domain value is passed from the client and used for metadata purposes only.

---

## **10. Future Enhancements**
- Automate Lambda trigger from SQS
- Persist OpenAI responses to S3 for audit

---

## **11. Conclusion**
This project demonstrates a scalable, serverless pipeline to convert job descriptions into domain-specific interview questions using AI, with full CI/CD and AWS integration.

