import os
import json
import openai
import time
from datetime import datetime
from dotenv import load_dotenv
from DBService.db_service import DBService

# Load environment variables
load_dotenv()

def log(message):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}", flush=True)

# Set OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")
if not openai.api_key:
    raise ValueError("OpenAI API key is missing in .env")

db_service = DBService()

def generate_questions_with_retries(prompt, max_retries=3, base_wait=2):
    retry_count = 0
    data = None
    while retry_count < max_retries:
        try:
            log(f"Sending prompt to OpenAI (attempt {retry_count + 1})")
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a professional interview assistant that returns only JSON with questions and answers."},
                    {"role": "user", "content": prompt}
                ]
            )
            content = response["choices"][0]["message"]["content"].strip()
            data = json.loads(content)
            break
        except Exception as e:
            log(f"Error during OpenAI call: {e}")
            retry_count += 1
            time.sleep(base_wait * (2 ** retry_count))
    if data is None:
        raise ValueError("OpenAI API failed to return valid JSON after retries.")
    return data

def extract_technologies(job_description):
    prompt = f"""
    Identify exactly 5 most important technologies mentioned in the following job description.
    Return the response strictly as JSON like:
    {{
        "technologies": ["Python", "AWS", "SQL"]
    }}

    Job Description:
    {job_description}
    """
    result = generate_questions_with_retries(prompt)
    return result.get("technologies", [])[:5]

def lambda_handler(event, context):
    try:
        log("Lambda function triggered.")
        log(f"Raw event: {json.dumps(event)}")

        payload = json.loads(event['Records'][0]['body']) if "Records" in event else event
        log(f"Parsed payload: {json.dumps(payload)}")

        job_description = payload.get('job_description') or payload.get('jobDescription')
        domain = payload.get('domain', [])
        submission_id = payload.get('submission_id') or payload.get('submissionId', 'unknown')
        submission_date = payload.get('submission_date') or payload.get('submissionDate', datetime.now().strftime('%Y-%m-%d'))

        log(f"Job Description: {job_description}")
        log(f"Domain: {domain}")
        log(f"Submission ID: {submission_id}")
        log(f"Submission Date: {submission_date}")

        if not job_description:
            raise ValueError("Job description is missing.")

        formatted_submission_date = f"D-{submission_date}"
        subtopics = [f"S-{submission_id}", formatted_submission_date]
        status = "PENDING"
        uploaded_by = "OpenAI"
        uploaded_date = datetime.today().date()
        uploaded_time = datetime.now().time()

        insert_query = """
            INSERT INTO question (
                id, question, answer, status, domains, technologies,
                subtopics, notes, uploaded_by, uploaded_date, uploaded_time
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        technologies = extract_technologies(job_description)
        log(f"Technologies found in job description: {technologies}")

        if not technologies:
            log("No technologies extracted. Skipping question generation.")
            return {'statusCode': 204, 'body': "No technologies found in job description."}

        all_insert_records = []
        current_max_id = db_service.get_max_question_id()

        for attempt in range(1, 3):
            prompt = f"""
            For the following technologies: {', '.join(technologies)}, generate up to 10 technical interview questions and answers for each one.

            Base your questions only on this job description:
            {job_description}

            Return strictly as JSON like:
            {{
                "questions": [
                    {{
                        "technology": "Python",
                        "question": "Explain Python's GIL.",
                        "answer": "The Global Interpreter Lock (GIL)..."
                    }}
                ]
            }}
            """
            result = generate_questions_with_retries(prompt)
            qna_pairs = result.get("questions", [])
            log(f"Total questions extracted: {len(qna_pairs)}")

            if len(qna_pairs) >= 40 or attempt == 2:
                break

        for qna in qna_pairs:
            if qna.get("question") and qna.get("answer"):
                current_max_id += 1
                all_insert_records.append((
                    current_max_id,
                    qna["question"],
                    qna["answer"],
                    status,
                    domain,
                    ["InterviewPrep"],
                    subtopics,
                    None,
                    uploaded_by,
                    uploaded_date,
                    uploaded_time
                ))

        if all_insert_records:
            log(f"Total questions to insert: {len(all_insert_records)}")
            log(f"Inserting batch of {len(all_insert_records)} questions")
            db_service.execute_batch_query(insert_query, all_insert_records)
            log(f"Batch inserted {len(all_insert_records)} questions successfully.")
        else:
            log("No valid questions to insert.")

        return {
            'statusCode': 200,
            'body': "Interview questions and answers successfully stored."
        }

    except json.JSONDecodeError as je:
        log(f"Invalid JSON in event: {je}")
        return {'statusCode': 400, 'body': "Invalid JSON format."}

    except Exception as e:
        log(f"Unhandled exception in Lambda: {e}")
        return {'statusCode': 500, 'body': f"Error: {str(e)}"}