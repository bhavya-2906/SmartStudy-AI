
import os
import json
import streamlit as st

from io import BytesIO
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader


# ==========================================
# 1. CONFIGURATION
# ==========================================

load_dotenv(override=True)

st.set_page_config(
    page_title="SmartStudy AI",
    page_icon="📚",
    layout="wide"
)

st.title("📚 SmartStudy AI")
st.subheader("AI-Powered Study Material and Quiz Generator")

st.write(
    "Upload your study material, attempt the quiz "
    "and check your performance with AI-generated explanations."
)


# ==========================================
# 2. SESSION STATE
# ==========================================

if "quiz" not in st.session_state:
    st.session_state.quiz = None

if "submitted" not in st.session_state:
    st.session_state.submitted = False

if "score" not in st.session_state:
    st.session_state.score = 0

if "file_signature" not in st.session_state:
    st.session_state.file_signature = None


# ==========================================
# 3. PDF UPLOAD
# ==========================================

uploaded_file = st.file_uploader(
    "Upload your study material (PDF)",
    type=["pdf"]
)

if uploaded_file is not None:

    # Detect when a different PDF is uploaded
    file_bytes = uploaded_file.getvalue()
    import hashlib

    current_signature = hashlib.md5(file_bytes).hexdigest()

    if current_signature != st.session_state.file_signature:

        st.session_state.quiz = None
        st.session_state.submitted = False
        st.session_state.score = 0
        st.session_state.file_signature = current_signature

        for key in list(st.session_state.keys()):
            if key.startswith("answer_"):
                del st.session_state[key]

    st.success(f"Uploaded: {uploaded_file.name}")


    # ======================================
    # 4. QUIZ SETTINGS
    # ======================================

    number_of_questions = st.slider(
        "Number of questions",
        min_value=5,
        max_value=20,
        value=10
    )


    # ======================================
    # 5. GENERATE QUIZ
    # ======================================

    if st.button("Generate Quiz", type="primary"):

        try:

            api_key = os.getenv("GROQ_API_KEY")
            model = os.getenv("GROQ_MODEL")

            if not api_key or not model:
                st.error(
                    "Groq API key or model is missing. "
                    "Check your .env file."
                )
                st.stop()


            # Read PDF
            with st.spinner("Reading your PDF..."):

                reader = PdfReader(BytesIO(file_bytes))

                pages = []

                for page_number, page in enumerate(
                    reader.pages, start=1
                ):

                    text = page.extract_text() or ""

                    if text.strip():

                        pages.append(
                            f"[Page {page_number}]\n{text}"
                        )

                document_text = "\n\n".join(pages)


            if not document_text.strip():

                st.error(
                    "No readable text found. "
                    "Your PDF may contain scanned images."
                )
                st.stop()


            # Generate questions using Groq
            with st.spinner(
                "Groq AI is generating your quiz..."
            ):

                client = Groq(api_key=api_key)

                response = client.chat.completions.create(

                    model=model,

                    messages=[
                        {
                            "role": "system",

                            "content": """
You are an educational quiz generator.

Generate multiple-choice questions ONLY
from the provided study material.

Return ONLY a valid JSON object.

Use this exact structure:

{
  "questions": [
    {
      "question": "Question text",
      "options": [
        "Option A",
        "Option B",
        "Option C",
        "Option D"
      ],
      "correct_answer": "Exact correct option text",
      "explanation": "Simple explanation",
      "source_page": 1
    }
  ]
}

IMPORTANT RULES:

1. Generate exactly the requested number of questions.
2. Every question must have exactly four options.
3. Only one option must be correct.
4. The correct_answer must exactly match one option.
5. Explanations must be based on the supplied material.
6. Do not invent facts.
7. Include the page number from the supplied page markers.
8. Do not include Markdown or code fences.
9. Return valid JSON only.
"""
                        },

                        {
                            "role": "user",

                            "content": f"""
Generate exactly {number_of_questions}
multiple-choice questions from this study material.

STUDY MATERIAL:

{document_text[:18000]}
"""
                        }
                    ],

                    response_format={
                        "type": "json_object"
                    },

                    temperature=0.2
                )


            # ==================================
            # 6. PARSE AI RESPONSE
            # ==================================

            result = response.choices[0].message.content

            quiz_data = json.loads(result)

            questions = quiz_data.get("questions", [])


            # ==================================
            # 7. VALIDATE QUESTIONS
            # ==================================

            if len(questions) != number_of_questions:

                raise ValueError(
                    f"Expected {number_of_questions} questions, "
                    f"but AI generated {len(questions)}."
                )

            for index, q in enumerate(questions):

                if not isinstance(q, dict):
                    raise ValueError(
                        f"Question {index + 1} has invalid format."
                    )

                options = q.get("options")

                if not isinstance(options, list) or len(options) != 4:
                    raise ValueError(
                        f"Question {index + 1} must have four options."
                    )

                if not all(
                    isinstance(option, str) and option.strip()
                    for option in options
                ):
                    raise ValueError(
                        f"Question {index + 1} has empty options."
                    )

                if len(set(options)) != 4:
                    raise ValueError(
                        f"Question {index + 1} has duplicate options."
                    )

                if not isinstance(q.get("question"), str) or not q["question"].strip():
                    raise ValueError(
                        f"Question {index + 1} is empty."
                    )

                if q.get("correct_answer") not in options:
                    raise ValueError(
                        f"Question {index + 1} has an invalid answer."
                    )

                if not isinstance(q.get("explanation"), str) or not q["explanation"].strip():
                    raise ValueError(
                        f"Question {index + 1} has no explanation."
                    )

                if not isinstance(q.get("source_page"), int):
                    q["source_page"] = "Not specified"


            # Save quiz
            st.session_state.quiz = questions
            st.session_state.submitted = False
            st.session_state.score = 0

            # Clear old answers
            for key in list(st.session_state.keys()):

                if key.startswith("answer_"):
                    del st.session_state[key]

            st.success("Your quiz is ready!")

            st.rerun()


        except json.JSONDecodeError:

            st.error(
                "AI returned invalid JSON. "
                "Please click Generate Quiz again."
            )

        except Exception as e:

            st.error(f"Quiz generation failed: {e}")


# ==========================================
# 8. DISPLAY INTERACTIVE QUIZ
# ==========================================

if st.session_state.quiz:

    questions = st.session_state.quiz

    st.divider()

    st.header("📝 Attempt Your Quiz")

    st.write(f"Total Questions: {len(questions)}")

    if not st.session_state.submitted:

        with st.form("quiz_form"):

            for i, q in enumerate(questions):

                st.markdown(f"### Question {i + 1}")

                st.write(q["question"])

                st.radio(
                    "Choose your answer:",
                    options=q["options"],
                    key=f"answer_{i}",
                    index=None
                )

                st.divider()


            submit_quiz = st.form_submit_button(
                "Submit Quiz",
                type="primary"
            )


        # ==================================
        # 9. CHECK ANSWERS
        # ==================================

        if submit_quiz:

            unanswered = []

            for i in range(len(questions)):

                if not st.session_state.get(f"answer_{i}"):

                    unanswered.append(i + 1)


            if unanswered:

                st.warning(
                    f"Please answer all questions. "
                    f"Unanswered questions: {unanswered}"
                )

            else:

                score = 0

                for i, q in enumerate(questions):

                    selected_answer = st.session_state[
                        f"answer_{i}"
                    ]

                    if selected_answer == q["correct_answer"]:

                        score += 1


                st.session_state.score = score
                st.session_state.submitted = True

                st.rerun()


# ==========================================
# 10. DISPLAY RESULTS
# ==========================================

if st.session_state.quiz and st.session_state.submitted:

    questions = st.session_state.quiz

    score = st.session_state.score

    total = len(questions)

    percentage = (score / total) * 100


    st.divider()

    st.header("🏆 Your Quiz Results")


    # Score cards
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Your Score",
        f"{score}/{total}"
    )

    col2.metric(
        "Percentage",
        f"{percentage:.1f}%"
    )

    col3.metric(
        "Incorrect Answers",
        total - score
    )


    # Performance message
    if percentage >= 80:

        st.success(
            "Excellent work! You have a strong understanding."
        )

    elif percentage >= 50:

        st.info(
            "Good effort! Keep practising to improve."
        )

    else:

        st.warning(
            "Keep learning. Review the explanations and try again."
        )


    # Answer review
    st.header("📖 Answer Review and Explanations")


    for i, q in enumerate(questions):

        selected_answer = st.session_state[
            f"answer_{i}"
        ]

        correct_answer = q["correct_answer"]


        st.markdown(f"### Question {i + 1}")

        st.write(q["question"])


        st.write(
            f"**Your Answer:** {selected_answer}"
        )


        if selected_answer == correct_answer:

            st.success("Correct answer! ✓")

        else:

            st.error("Incorrect answer.")


        st.write(
            f"**Correct Answer:** {correct_answer}"
        )


        st.info(
            f"**Explanation:** {q['explanation']}"
        )


        st.caption(
            f"Source: Page {q['source_page']}"
        )

        st.divider()


    # Generate another quiz
    if st.button("🔄 Generate New Quiz"):

        st.session_state.quiz = None
        st.session_state.submitted = False
        st.session_state.score = 0

        for key in list(st.session_state.keys()):

            if key.startswith("answer_"):
                del st.session_state[key]

        st.rerun()


# ==========================================
# 11. FOOTER
# ==========================================

st.divider()

st.caption(
    "SmartStudy AI | Multi-Agent Study Material and Quiz Generator"
)
