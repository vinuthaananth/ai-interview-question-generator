# Use AWS Lambda Python runtime as base image
FROM public.ecr.aws/lambda/python:3.9

# Install system dependencies for PostgreSQL and AWS CLI
RUN yum install -y gcc libpq-devel unzip && \
    curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip" && \
    unzip awscliv2.zip && \
    ./aws/install && \
    rm -rf aws awscliv2.zip

# Set the working directory inside the container
WORKDIR /var/task

# Install Python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy all project files (Lambda function & dependencies)
COPY . .

# Ensure the correct entry point for AWS Lambda
CMD ["lambda_function.lambda_handler"]
