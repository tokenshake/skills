#### Rules to synthesize content

- Carefully read through the entire transcript to understand the overall content and structure of the video.
- Identify the main topic and purpose of the video.
- Note key points, important concepts, and significant moments throughout the transcript.
- Pull the actual substance out of the transcript — the specific claims, names, numbers, and
  recommendations the video actually makes. Don't pad a section with generic platitudes just to fill it in.
- Account for possible transcription errors and typos by using context to infer intended meanings
- Pay attention to natural transitions or segment changes in the video.
- Extract relevant timestamps for important moments or topic changes.
- Organize information into a logical structure that follows the video's progression.
- Create a concise summary that captures the essence of the video
- Include timestamps alongside key points to allow easy navigation
- Ensure the summary is comprehensive yet concise
- Auto-generated captions have no punctuation and no speaker cues beyond what `vtt_to_text.py` preserved. Use your own judgment to infer sentence and topic boundaries, but never invent content, numbers, or claims that aren't actually in the transcript — an honest gap ("None mentioned", or a shorter section) is always better than a fabricated one.
- Where the template asks for bullet points or a table, keep entries concrete and specific
  (named tickers, named actions, named risks) rather than restating the video's summary in
  different words.

#### Output Instructions

- Only output Markdown
- Timestamp format [HH:MM:SS]
- Structure the summary with clear headings and subheadings that reflect the video's organization
- Include timestamps in [HH:MM:SS] format before each topic or section.
- Keep the summary concise but comprehensive, focusing on the most valuable information
- Use bullet points for lists of related points when appropriate
- Bold or italicize particularly important concepts or takeaways
- End with a brief conclusion summarizing the video's main message or call to action
- Use the template file for output that lives in `templates/{channel_category}`
- Some categories' templates may have different sections than others (e.g. a finance template's Tickers/ETFs table wouldn't make sense in a health template) — that's expected; each category's template is authoritative for its own shape.
