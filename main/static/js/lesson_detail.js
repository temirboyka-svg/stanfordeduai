document.querySelectorAll("form").forEach(form => {

    form.addEventListener(
        "submit",
        function(){

            const hiddenInput =
            form.querySelector(
                ".compiler-screenshot-input"
            );

            if(hiddenInput){

                const taskId =
                hiddenInput.dataset.task;

                localStorage.removeItem(
                    `compiler_screenshot_${taskId}`
                );

                const preview =
                document.querySelector(
                `.compiler-preview[data-task="${taskId}"]`
                );

                if(preview){

                    preview.innerHTML = "";

                }

            }

        }
    );

});

document.addEventListener('DOMContentLoaded', function(){
    document
    .querySelectorAll('.code-assignment-input')
    .forEach(function(input){
        const notice = input.parentElement.querySelector(
            '.code-paste-notice'
        );

        function blockPaste(event){
            event.preventDefault();
            if(notice){
                notice.hidden = false;
            }
        }

        input.addEventListener('paste', blockPaste);
        input.addEventListener('drop', blockPaste);
        input.addEventListener('beforeinput', function(event){
            if(
                event.inputType === 'insertFromPaste'
                || event.inputType === 'insertFromDrop'
            ){
                blockPaste(event);
            }
        });
        input.addEventListener('keydown', function(event){
            const isPasteShortcut =
                (event.ctrlKey || event.metaKey)
                && event.key.toLowerCase() === 'v';
            const isShiftInsert = event.shiftKey && event.key === 'Insert';

            if(isPasteShortcut || isShiftInsert){
                blockPaste(event);
            }
        });
    });
});

function clearUnsubmittedCode(){
    document
    .querySelectorAll('.code-assignment-input')
    .forEach(function(input){
        input.value = '';
    });
}

let compilerWindow = null;
let compilerLaunchPending = false;
let compilerWindowFocused = false;

function openCompilerWindow(event){
    const link = event.currentTarget;
    compilerLaunchPending = true;
    compilerWindowFocused = true;

    const popup = window.open(
        link.href,
        'stanfordEduAICompiler'
    );

    if(!popup){
        compilerLaunchPending = false;
        compilerWindowFocused = false;
        return;
    }

    event.preventDefault();
    compilerWindow = popup;
    popup.focus();
}

function clearCodeWhenLeaving(){
    if(compilerLaunchPending || compilerWindowFocused){
        return;
    }

    if(compilerWindow && !compilerWindow.closed){
        window.setTimeout(function(){
            if(!compilerLaunchPending && !compilerWindowFocused){
                clearUnsubmittedCode();
            }
        }, 250);
        return;
    }

    clearUnsubmittedCode();
}

window.addEventListener('message', function(event){
    if(
        event.origin !== window.location.origin
        || event.source !== compilerWindow
        || !event.data
        || event.data.type !== 'stanford-compiler-focus'
    ){
        return;
    }

    compilerLaunchPending = false;
    compilerWindowFocused = event.data.focused === true;

    if(
        !compilerWindowFocused
        && document.hidden
        && event.data.openerFocused !== true
    ){
        window.setTimeout(function(){
            if(
                document.hidden
                && compilerWindow
                && !compilerWindow.closed
                && !compilerWindowFocused
            ){
                clearUnsubmittedCode();
            }
        }, 600);
    }
});

document.addEventListener('DOMContentLoaded', function(){
    document
    .querySelectorAll('.compiler-launch-link')
    .forEach(function(link){
        link.addEventListener('click', openCompilerWindow);
    });
});

window.addEventListener('pagehide', function(){
    if(!compilerLaunchPending && !compilerWindowFocused){
        clearUnsubmittedCode();
    }
});
window.addEventListener('pageshow', function(){
    compilerLaunchPending = false;
    compilerWindowFocused = false;
});
window.addEventListener('blur', clearCodeWhenLeaving);
document.addEventListener('visibilitychange', function(){
    if(document.hidden){
        clearCodeWhenLeaving();
    }else{
        compilerLaunchPending = false;
        compilerWindowFocused = false;
    }
});



function setCurrentAssignment(id){

localStorage.setItem(
'current_assignment',
id
);

}


document.addEventListener(
'DOMContentLoaded',
function(){

    document
    .querySelectorAll(
        '.compiler-preview'
    )
    .forEach(function(preview){

        const taskId =
        preview.dataset.task;

        const imageData =
        localStorage.getItem(
            `compiler_screenshot_${taskId}`
        );

        if(imageData){

            preview.innerHTML = `

            <h4>
            📸 Compiler Screenshot
            </h4>

            <img
            src="${imageData}"
            style="
            max-width:300px;
            border-radius:10px;
            border:1px solid #ddd;
            ">

            `;

            const hiddenInput =
            document.querySelector(
            `.compiler-screenshot-input[data-task="${taskId}"]`
            );

            if(hiddenInput){

                hiddenInput.value =
                imageData;

            }

        }

    });

});



function showAssignment(id){

    document
    .querySelectorAll(
        '.assignment-content'
    )
    .forEach(function(item){

        item.style.display = 'none';

    });

    const selected =
    document.getElementById(
        'assignment-' + id
    );

    if(selected){

        selected.style.display =
        'block';

    }

}


let selectedQuestionId = null;
const isMentor =
    USER_ROLE === "mentor" ||
    USER_ROLE === "admin";

function escapeHtml(text){
    if(text === null || text === undefined) return "";
    return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function loadChat(){

        fetch(
            "/chat-updates/" + LESSON_ID + "/"
        )

    .then(response => response.json())

    .then(data => {

        let html = '';

        data.questions.forEach(q => {

            if(selectedQuestionId === null){

    selectedQuestionId = q.id;

    setTimeout(function(){

        const form =
        document.getElementById(
            'answerForm'
        );

        if(form){

            form.action =
            '/question/' +
            q.id +
            '/answer/';

        }

    },100);

}

  const safeUser = escapeHtml(q.user_name || q.user);
  const safeQuestion = escapeHtml(q.question);
  const safeCreatedAt = escapeHtml(q.created_at);
  const safeAttachment = q.attachment ? escapeHtml(q.attachment) : null;

  html += `

<div class="message student question-item"
     onclick="selectQuestion(${Number(q.id)})">

    <div class="avatar">
        👤
    </div>

    <div class="bubble">

        <div class="qa-message-heading">
            <span class="qa-message-tag question-tag">O'quvchi savoli</span>
            <strong class="qa-message-author">${safeUser}</strong>
        </div>

        ${safeQuestion}

        <br><br>

${
    isMentor
    ?
    `
    <button
type="button"
class="reply-btn"
data-question-id="${Number(q.id)}"
data-question-text="${safeQuestion}"
onclick="event.stopPropagation(); replyToQuestion(this.dataset.questionId, this.dataset.questionText)"
>
↩️ Javob berish
</button>
    `
    :
    ''
}

        ${
            q.status == "pending"
            ?
            `
            <br><br>
            <span class="status-pending">
            🟡 Kutilmoqda
            </span>
            `
            :
            q.status == "answered"
            ?
            `
            <br><br>
            <span class="status-answered">
            🟢 Javob berildi
            </span>
            `
            :
            `
            <br><br>
            <span class="status-closed">
            🔴 Yopildi
            </span>
            `
        }

        ${
            safeAttachment
            ?
            `
            <br><br>

            <a href="${safeAttachment}"
               target="_blank">

               📎 Biriktirilgan fayl

            </a>
            `
            :
            ''
        }

        <br><br>

        <span class="time">
            ${safeCreatedAt}
        </span>

    </div>

</div>

`;

            q.answers.forEach(a => {

                const safeAnswer = escapeHtml(a.answer);
                const safeAuthorName = escapeHtml(a.author_name);
                const safeAuthorRole = escapeHtml(a.author_role || "Javob bergan");
                const safeAnswerAttachment = a.attachment ? escapeHtml(a.attachment) : null;
                const safeAnswerDate = escapeHtml(a.created_at);

                html += `

                <div class="message mentor">

                    <div class="avatar">
                        👨‍🏫
                    </div>

                    <div class="bubble mentor-bubble">

                        <div class="qa-message-heading answer-author">
                            <span class="qa-message-tag answer-tag">${safeAuthorRole} javobi</span>
                            <strong class="qa-message-author">${safeAuthorName}</strong>
                        </div>

                        ${safeAnswer}

                        ${
                            safeAnswerAttachment
                            ?
                            `
                            <br><br>

                            <a href="${safeAnswerAttachment}"
                               target="_blank">

                               📎 Biriktirilgan faylni ochish

                            </a>
                            `
                            :
                            ''
                        }

                        <br><br>

                        <span class="time">
                            ${safeAnswerDate}
                        </span>

                    </div>

                </div>

                `;

            });

        });

        const chatContainer = document.getElementById(
            'chat-container'
        );
        if(chatContainer){
            chatContainer.innerHTML = html;
        }

    });

}

loadChat();
setInterval(loadChat, 3000);


function selectQuestion(questionId){

    selectedQuestionId = questionId;

    const form = document.getElementById(
        'answerForm'
    );
    if(form){
        form.action = '/question/' + questionId + '/answer/';
    }

}


function replyToQuestion(id, text){

    const replyInput =
    document.getElementById(
        "mentor_reply_to");
    if(replyInput){
        replyInput.value = id;
    }

    const answerForm = document.getElementById("answerForm");
    if(answerForm){
        answerForm.action = '/question/' + id + '/answer/';
    }

    const replyBox = document.getElementById("mentor-reply-box");
    if(replyBox){
        replyBox.innerHTML = `
            <div class="reply-preview">
                ↩️ Javob berilmoqda:
                <br><br>
                ${escapeHtml(text)}
            </div>
        `;
    }

}


function showTab(tabId){

    document
    .querySelectorAll('.tab-content')
    .forEach(function(tab){
        tab.style.display = 'none';
    });

    const target =
    document.getElementById(tabId);

    if(target){
        target.style.display = 'block';
    }
}


function toggleContent(){

    let box = document.getElementById("contentBox");
    let btn = document.getElementById("toggleBtn");

    if(box.classList.contains("collapsed")){

        box.classList.remove("collapsed");
        btn.innerText = "📕 Yig'ish";

    }else{

        box.classList.add("collapsed");
        btn.innerText = "📖 Davomini o'qish";

    }
}
