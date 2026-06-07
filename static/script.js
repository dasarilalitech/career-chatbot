const questions = [
    "Do you like Coding?",
    "Are you good at Math?",
    "Do you enjoy Designing?",
    "Are your Communication skills good?",
    "Do you like Management roles?"
];

let answers = {
    coding: 0,
    math: 0,
    design: 0,
    communication: 0,
    management: 0
};

let currentQuestion = 0;
let finished = false;
let recognition = null;

const positiveWords = ["yes", "yeah", "yep", "sure", "ok", "okay", "correct", "true"];
const negativeWords = ["no", "nope", "nah", "not", "false"];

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

function addMessage(text, sender) {
    const chatBox = document.getElementById("chatBox");

    const msg = document.createElement("div");
    msg.classList.add("message", sender);
    msg.innerHTML = text;

    chatBox.appendChild(msg);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function showTyping() {
    const chatBox = document.getElementById("chatBox");

    const msg = document.createElement("div");
    msg.classList.add("message", "bot");
    msg.id = "typing";
    msg.innerHTML = "AI is typing...";
    chatBox.appendChild(msg);

    chatBox.scrollTop = chatBox.scrollHeight;
}

function removeTyping() {
    const typing = document.getElementById("typing");
    if (typing) typing.remove();
}

function normalizeAnswer(text) {
    const cleanText = String(text || "")
        .toLowerCase()
        .replace(/[^\w\s]/g, "")
        .trim();

    const words = cleanText.split(/\s+/);

    if (positiveWords.some(word => words.includes(word))) return "yes";
    if (negativeWords.some(word => words.includes(word))) return "no";

    return cleanText;
}

function processAnswer(text) {
    if (finished) return false;

    text = normalizeAnswer(text);

    if (text !== "yes" && text !== "no") {
        const warning = "Please answer only yes or no.";
        addMessage(warning, "bot");
        speak(warning);
        return false;
    }

    addMessage(text, "user");

    const value = text === "yes" ? 1 : 0;

    if (currentQuestion === 0) answers.coding = value;
    if (currentQuestion === 1) answers.math = value;
    if (currentQuestion === 2) answers.design = value;
    if (currentQuestion === 3) answers.communication = value;
    if (currentQuestion === 4) answers.management = value;

    currentQuestion++;

    showTyping();

    setTimeout(() => {
        removeTyping();

        if (currentQuestion < questions.length) {
            addMessage(questions[currentQuestion], "bot");
            speak(questions[currentQuestion]);
            return;
        }

        fetch("/predict", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(answers)
        })
        .then(response => response.json())
        .then(data => {
            const result = "Best Career For You is " + data.career;
            addMessage("<b>" + result + "</b>", "bot");
            speak(result);
            finished = true;
        })
        .catch(() => {
            const error = "Sorry, I could not get the prediction right now.";
            addMessage(error, "bot");
            speak(error);
        });
    }, 700);

    return true;
}

function sendMessage() {
    const input = document.getElementById("userInput");
    const text = input.value;
    input.value = "";
    processAnswer(text);
}

function quickAnswer(answer) {
    processAnswer(answer);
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
    setVoiceStatus("Listening... say yes or no.", true);
    recognition.start();

    recognition.onresult = function(event) {
        const text = event.results[0][0].transcript;
        setVoiceStatus("Heard: " + text, false);
        processAnswer(text);
    };

    recognition.onerror = function() {
        setVoiceStatus("Voice input stopped. Try again.", false);
    };

    recognition.onend = function() {
        const voiceBtn = document.getElementById("voiceBtn");
        if (voiceBtn) voiceBtn.classList.remove("listening");
    };
}

document.getElementById("userInput").addEventListener("keypress", function(e) {
    if (e.key === "Enter") {
        sendMessage();
    }
});

window.onload = function() {
    addMessage("Hello, I will help you choose a career.", "bot");
    addMessage(questions[0], "bot");
    speak("Hello. I will help you choose a career. " + questions[0]);
};
