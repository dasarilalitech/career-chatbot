let recognition = null;
let waitingForReply = false;

function speak(text) {
    if (!("speechSynthesis" in window)) return;

    speechSynthesis.cancel();
    const msg = new SpeechSynthesisUtterance(text);
    msg.lang = "en-US";
    msg.rate = 0.95;
    msg.pitch = 1;
    speechSynthesis.speak(msg);
}

function stopSpeaking() {
    if ("speechSynthesis" in window) {
        speechSynthesis.cancel();
    }
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function addMessage(text, sender) {
    const chatBox = document.getElementById("chatBox");
    const msg = document.createElement("div");

    msg.classList.add("message", sender);
    msg.innerHTML = escapeHtml(text).replace(/\n/g, "<br>");

    chatBox.appendChild(msg);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function showTyping() {
    const chatBox = document.getElementById("chatBox");
    const msg = document.createElement("div");

    msg.classList.add("message", "bot");
    msg.id = "typing";
    msg.textContent = "Thinking...";
    chatBox.appendChild(msg);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function removeTyping() {
    const typing = document.getElementById("typing");
    if (typing) typing.remove();
}

function setInputState(disabled) {
    waitingForReply = disabled;
    document.getElementById("userInput").disabled = disabled;
    document.getElementById("sendBtn").disabled = disabled;
}

function sendMessage(textFromVoice) {
    if (waitingForReply) return;

    const input = document.getElementById("userInput");
    const text = String(textFromVoice || input.value || "").trim();

    if (!text) return;

    input.value = "";
    addMessage(text, "user");
    showTyping();
    setInputState(true);

    fetch("/chat", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            message: text,
            csrf_token: window.CSRF_TOKEN
        })
    })
    .then(response => response.json())
    .then(data => {
        removeTyping();
        const reply = data.reply || data.error || "I could not reply right now.";
        addMessage(reply, "bot");
        speak(reply);
    })
    .catch(() => {
        removeTyping();
        const error = "Sorry, I could not connect to the chatbot server.";
        addMessage(error, "bot");
        speak(error);
    })
    .finally(() => {
        setInputState(false);
        input.focus();
    });
}

function quickPrompt(prompt) {
    sendMessage(prompt);
}

function setVoiceStatus(message, isListening = false) {
    const status = document.getElementById("voiceStatus");
    const voiceBtn = document.getElementById("voiceBtn");

    if (status) status.textContent = message;
    if (voiceBtn) voiceBtn.classList.toggle("listening", isListening);
}

function startListening() {
    const SpeechRecognition =
        window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        const message = "Voice input is not supported in this browser.";
        addMessage(message, "bot");
        speak(message);
        return;
    }

    if (recognition) recognition.abort();

    recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setVoiceStatus("Listening...", true);
    recognition.start();

    recognition.onresult = function(event) {
        const text = event.results[0][0].transcript;
        setVoiceStatus("Heard: " + text, false);
        sendMessage(text);
    };

    recognition.onerror = function() {
        setVoiceStatus("Voice input stopped. Try again.", false);
    };

    recognition.onend = function() {
        const voiceBtn = document.getElementById("voiceBtn");
        if (voiceBtn) voiceBtn.classList.remove("listening");
    };
}

document.getElementById("userInput").addEventListener("keydown", function(e) {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

window.onload = function() {
    const greeting = "Hello. I can answer questions, explain concepts, write study or career content, brainstorm ideas, and talk with you about studies, exams, skills, courses, jobs, internships, and career guidance. Please send only study or career questions and related URLs.";
    addMessage(greeting, "bot");
    speak(greeting);
    document.getElementById("userInput").focus();
};
