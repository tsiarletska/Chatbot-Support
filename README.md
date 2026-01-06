# Project description
This project is the RAG-based project, which allows users to receive the answers to their queries based on the working instruction localted in the knowledge base.   
The commnication between user and AI happend via Telegram chatbot.   

# Project structure
Data folder contains the knowledge base, following the nestes structure.  
ingest.py - rebuild index in Pinecone if there were any changes done in the knowledge base  
main.py - loads env variables, defines system prompt, builds or rebuild the index, links to the chatbot in Telegram, defines assessment of the bot's responce by the user, collects the data for the analystics as well as locate the gathered data to specified Google Sheet document.  
test_gemini.py - outputs available for usage Gemini models.  

