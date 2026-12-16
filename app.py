
import os
import time
import tempfile

import streamlit as st
from google import genai


# ----------------------------------
# PAGE CONFIGURATION
# ----------------------------------

st.set_page_config(
    page_title="SmartSum AI",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 SmartSum AI")
st.caption("Your intelligent assistant for videos, writing and learning.")

# ----------------------------------
# API CONNECTION
# ----------------------------------

def get_client():
    try:
        api_key = st.secrets.get("GEMINI_API_KEY")
    except Exception:
        api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        st.error("Please configure your Gemini API key.")
        st.stop()

    return genai.Client(api_key=api_key)


MODEL = "gemini-3.8-flash"


# ----------------------------------
# TEXT GENERATION
# ----------------------------------

def generate_text(prompt):
    client = get_client()

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt
    )

    return response.text or "No response generated."


# ----------------------------------
# LARGE TEXT SUMMARIZATION
# ----------------------------------

def split_text(text, chunk_size=18000):
    return [
        text[i:i + chunk_size]
        for i in range(0, len(text), chunk_size)
    ]


def summarize_long_text(text, style):

    chunks = split_text(text)

    summaries = []

    progress = st.progress(0)
    status = st.empty()

    for index, chunk in enumerate(chunks):

        status.write(
            f"Processing section {index + 1} of {len(chunks)}..."
        )

        prompt = f"""
        Summarize the following section.

        Summary style: {style}

        Preserve important facts, concepts, names,
        dates and key information.

        Content:
        {chunk}
        """

        summaries.append(generate_text(prompt))

        progress.progress((index + 1) / len(chunks))

    if len(summaries) == 1:
        return summaries[0]

    status.write("Combining all sections...")

    final_prompt = f"""
    Combine these section summaries into one coherent
    summary of the original document.

    Remove repeated information.
    Preserve important details and the original meaning.

    Section summaries:
    {chr(10).join(summaries)}
    """

    return generate_text(final_prompt)


# ----------------------------------
# VIDEO SUMMARIZATION
# ----------------------------------

def summarize_video(uploaded_video):

    client = get_client()

    video_file = None

    try:
        suffix = os.path.splitext(uploaded_video.name)[1]

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=suffix
        ) as temp_file:

            temp_file.write(uploaded_video.getvalue())
            temp_path = temp_file.name

        try:
            video_file = client.files.upload(file=temp_path)
        finally:
            os.remove(temp_path)

        status = st.empty()
        status.info("Uploading and processing video...")

        start_time = time.time()
        timeout = 600

        while True:

            state = getattr(
                video_file.state,
                "name",
                str(video_file.state)
            ).upper()

            if state == "ACTIVE":
                break

            if state in ("FAILED", "ERROR"):
                raise RuntimeError("Gemini could not process this video.")

            if time.time() - start_time > timeout:
                raise TimeoutError("Video processing took too long.")

            time.sleep(5)

            video_file = client.files.get(name=video_file.name)

        status.info("Generating video summary...")

        response = client.models.generate_content(
            model=MODEL,
            contents=[
                video_file,
                """
                Analyze this video and create:

                1. A clear overall summary.
                2. The main topics discussed.
                3. Important key points.
                4. Important timestamps when available.
                5. Main conclusions.

                Use headings and organized bullet points.
                Do not invent information.
                """
            ]
        )

        status.empty()

        return response.text or "No summary generated."

    finally:
        if video_file is not None:
            try:
                client.files.delete(name=video_file.name)
            except Exception:
                pass


# ----------------------------------
# STUDY NOTES AND QUIZ
# ----------------------------------

def generate_study_material(content):

    prompt = f"""
    You are an educational study assistant.

    Based on the following content, generate:

    SECTION 1: STUDY NOTES
    - Main concepts
    - Important definitions
    - Key points
    - Short explanations

    SECTION 2: PRACTICE QUIZ
    - Five multiple-choice questions
    - Four answer options per question
    - Mark the correct answer
    - Explain each correct answer briefly

    Make everything accurate and easy to understand.

    Content:
    {content}
    """

    return generate_text(prompt)


# ----------------------------------
# SIDEBAR
# ----------------------------------

with st.sidebar:

    st.title("🧠 SmartSum AI")

    st.write("Your AI productivity workspace.")

    page = st.radio(
        "Choose a feature",
        [
            "🎬 Video Summarizer",
            "📝 Writing Summarizer",
            "🎓 Study Notes & Quiz"
        ]
    )

    st.divider()

    st.caption("Powered by Google Gemini")


# ----------------------------------
# FEATURE 1: VIDEO SUMMARIZER
# ----------------------------------

if page == "🎬 Video Summarizer":

    st.header("🎬 AI Video Summarizer")

    st.write(
        "Upload a video and let AI extract its important information."
    )

    video = st.file_uploader(
        "Upload your video",
        type=["mp4", "mov", "mpeg", "webm"],
        max_upload_size=200
    )

    if video:

        st.video(video)

        if st.button("Generate Video Summary", type="primary"):

            try:
                with st.spinner("Analyzing your video..."):

                    result = summarize_video(video)

                st.session_state["last_content"] = result

                st.success("Video summary completed!")

                st.markdown(result)

                st.download_button(
                    "Download Summary",
                    result,
                    file_name="video_summary.txt"
                )

            except Exception as error:
                st.error(f"Something went wrong: {error}")


# ----------------------------------
# FEATURE 2: WRITING SUMMARIZER
# ----------------------------------

elif page == "📝 Writing Summarizer":

    st.header("📝 AI Writing Summarizer")

    st.write("Summarize long documents, articles and notes.")

    uploaded_text = st.file_uploader(
        "Upload a text file (optional)",
        type=["txt", "md"]
    )

    default_text = ""

    if uploaded_text:
        default_text = uploaded_text.getvalue().decode(
            "utf-8-sig",
            errors="replace"
        )

    text_input = st.text_area(
        "Paste your content here",
        value=default_text,
        height=300,
        placeholder="Paste your long article, notes or document..."
    )

    style = st.selectbox(
        "Choose summary length",
        ["Short", "Medium", "Detailed"]
    )

    if st.button("Summarize Writing", type="primary"):

        if not text_input.strip():

            st.warning("Please enter some text first.")

        else:

            try:
                with st.spinner("Summarizing your content..."):

                    result = summarize_long_text(
                        text_input,
                        style
                    )

                st.session_state["last_content"] = result

                st.success("Summary generated!")

                st.markdown(result)

                st.download_button(
                    "Download Summary",
                    result,
                    file_name="writing_summary.txt"
                )

            except Exception as error:
                st.error(f"Something went wrong: {error}")


# ----------------------------------
# FEATURE 3: STUDY NOTES & QUIZ
# ----------------------------------

elif page == "🎓 Study Notes & Quiz":

    st.header("🎓 AI Study Notes & Quiz Generator")

    st.write(
        "Turn your content into useful study notes and practice questions."
    )

    if st.session_state.get("last_content"):

        if st.button("Use My Last Summary"):

            st.session_state["study_input"] = (
                st.session_state["last_content"]
            )

    study_content = st.text_area(
        "Enter your study material",
        height=300,
        key="study_input",
        placeholder="Paste your lesson, notes or summary here..."
    )

    if st.button("Generate Study Material", type="primary"):

        if not study_content.strip():

            st.warning("Please enter some study content.")

        else:

            try:
                with st.spinner("Creating notes and quiz..."):

                    result = generate_study_material(
                        study_content
                    )

                st.success("Study material generated!")

                st.markdown(result)

                st.download_button(
                    "Download Study Material",
                    result,
                    file_name="study_material.txt"
                )

            except Exception as error:
                st.error(f"Something went wrong: {error}")


# ----------------------------------
# FOOTER
# ----------------------------------

st.divider()

st.caption(
    "SmartSum AI | Built with Python, Streamlit and Google Gemini"
)
