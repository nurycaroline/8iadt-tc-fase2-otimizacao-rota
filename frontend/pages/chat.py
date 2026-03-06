import streamlit as st

st.header("Chat")
st.info("Implementação futura — integração com LLM")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Olá! Sou o assistente de otimização de rotas. Em breve poderei ajudá-lo com informações sobre entregas e insumos."}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Digite sua mensagem..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    response = "Desculpe, ainda não estou conectado a um modelo de linguagem. Esta funcionalidade será implementada em breve!"
    st.session_state.messages.append({"role": "assistant", "content": response})
    with st.chat_message("assistant"):
        st.markdown(response)
