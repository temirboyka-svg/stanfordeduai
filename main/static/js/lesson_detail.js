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

let compilerLaunchPending = false;
let compilerWindowFocused = false;
let compilerSessionToken = null;
let compilerFocusStorageKey = null;
let pendingCodeClearTimer = null;
const compilerActivityStorageKey = 'stanford-compiler-tab-active';

function cancelPendingCodeClear(){
    window.clearTimeout(pendingCodeClearTimer);
    pendingCodeClearTimer = null;
}

function scheduleCodeClear(){
    cancelPendingCodeClear();
    pendingCodeClearTimer = window.setTimeout(function(){
        if(
            (document.hidden || !document.hasFocus())
            && !compilerLaunchPending
            && !compilerWindowFocused
        ){
            clearUnsubmittedCode();
        }
    }, 1000);
}

function openCompilerWindow(event){
    const link = event.currentTarget;
    compilerSessionToken =
        Date.now().toString(36)
        + '-'
        + Math.random().toString(36).slice(2);
    compilerFocusStorageKey =
        'stanford-compiler-focus:' + compilerSessionToken;

    const compilerUrl = new URL(link.href, window.location.href);
    compilerUrl.searchParams.set(
        'compiler_session',
        compilerSessionToken
    );
    link.href = compilerUrl.toString();

    compilerLaunchPending = true;
    compilerWindowFocused = true;
}

function clearCodeWhenLeaving(){
    if(compilerLaunchPending || compilerWindowFocused){
        cancelPendingCodeClear();
        return;
    }

    scheduleCodeClear();
}

window.addEventListener('storage', function(event){
    if(
        event.key !== compilerActivityStorageKey
        && (
            !compilerFocusStorageKey
            || event.key !== compilerFocusStorageKey
        )
    ){
        return;
    }

    compilerWindowFocused = event.newValue === '1';
    if(compilerWindowFocused){
        compilerLaunchPending = false;
        cancelPendingCodeClear();
    }else if(document.hidden || !document.hasFocus()){
        compilerLaunchPending = false;
        scheduleCodeClear();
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
    cancelPendingCodeClear();
});
window.addEventListener('blur', clearCodeWhenLeaving);
document.addEventListener('visibilitychange', function(){
    if(document.hidden){
        clearCodeWhenLeaving();
    }else{
        compilerLaunchPending = false;
        compilerWindowFocused = false;
        cancelPendingCodeClear();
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

    window.dispatchEvent(new CustomEvent('assignment-shown', {
        detail: {id: id}
    }));

    document
    .querySelectorAll('.assignment-btn[data-assignment-target]')
    .forEach(function(button){
        button.setAttribute(
            'aria-pressed',
            button.dataset.assignmentTarget === String(id) ? 'true' : 'false'
        );
    });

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

    const target = document.getElementById(tabId);
    if(!target){
        return;
    }

    document.querySelectorAll('.tab-content').forEach(function(tab){
        tab.hidden = true;
        tab.style.display = 'none';
    });

    target.hidden = false;
    target.style.display = 'block';

    document.querySelectorAll('.tab-btn[data-tab-target]').forEach(function(button){
        button.setAttribute(
            'aria-selected',
            button.dataset.tabTarget === tabId ? 'true' : 'false'
        );
    });
}

document.querySelectorAll('.tab-btn[data-tab-target]').forEach(function(button){
    button.addEventListener('click', function(){
        showTab(button.dataset.tabTarget);
    });
});

document.addEventListener('DOMContentLoaded', function(){
    const assignmentsButton = document.getElementById(
        'assignments-tab-button'
    );
    const assignmentId = assignmentsButton
        ? assignmentsButton.dataset.initialAssignment
        : '';
    if(!assignmentId){
        return;
    }

    const assignmentButton = Array.from(
        document.querySelectorAll('.assignment-btn[data-assignment-target]')
    ).find(function(button){
        return button.dataset.assignmentTarget === assignmentId;
    });
    if(!assignmentButton){
        return;
    }

    showTab('assignments');
    showAssignment(assignmentId);
    setCurrentAssignment(assignmentId);
    document.getElementById('assignments').scrollIntoView({
        block: 'start'
    });
});
