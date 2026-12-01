(function(){
    const panel = document.querySelector('[data-ai-assignment-generator]');
    if(!panel){
        return;
    }

    const form = panel.closest('form');
    const topic = panel.querySelector('[data-ai-topic]');
    const questionCount = panel.querySelector('[data-ai-question-count]');
    const levelPreference = panel.querySelector('[data-ai-level-preference]');
    const button = panel.querySelector('[data-ai-generate]');
    const status = panel.querySelector('[data-ai-status]');
    const csrfInput = form && form.querySelector('[name=csrfmiddlewaretoken]');

    if(!form || !topic || !questionCount || !levelPreference || !button || !status){
        return;
    }

    function setFormValue(name, value){
        const field = form.querySelector('[name="' + name + '"]');
        if(!field){
            return;
        }
        field.value = value;
        field.dispatchEvent(new Event('input', {bubbles: true}));
        field.dispatchEvent(new Event('change', {bubbles: true}));
    }

    function getEditor(){
        if(window.assignmentEditor){
            return Promise.resolve(window.assignmentEditor);
        }
        return window.assignmentEditorReady || Promise.resolve(null);
    }

    button.addEventListener('click', async function(){
        const topicText = topic.value.trim();
        if(!topicText){
            status.textContent = 'Vazifa mavzusini yoki talabni yozing.';
            status.dataset.state = 'error';
            topic.focus();
            return;
        }
        if(!csrfInput){
            status.textContent = 'Xavfsizlik tokeni topilmadi. Sahifani yangilang.';
            status.dataset.state = 'error';
            return;
        }

        const lessonSelect = form.querySelector('[name=lesson]');
        const lessonId = Number(panel.dataset.lessonId || (lessonSelect && lessonSelect.value));
        if(!Number.isInteger(lessonId) || lessonId < 1){
            status.textContent = 'Avval darsni tanlang.';
            status.dataset.state = 'error';
            return;
        }

        const scoreField = form.querySelector('[name=score]');
        const score = Number(scoreField && scoreField.value);
        if(!Number.isInteger(score) || score < 1 || score > 5){
            status.textContent = 'Maksimal ball 1 dan 5 gacha bo‘lishi kerak.';
            status.dataset.state = 'error';
            return;
        }

        const requestedQuestionCount = Number(questionCount.value);
        if(!Number.isInteger(requestedQuestionCount) ||
            requestedQuestionCount < 1 ||
            requestedQuestionCount > 10){
            status.textContent = 'Masalalar soni 1 dan 10 gacha bo‘lishi kerak.';
            status.dataset.state = 'error';
            questionCount.focus();
            return;
        }

        const editor = await getEditor();
        if(!editor || typeof window.getAssignmentEditorParts !== 'function'){
            status.textContent = 'Vazifa muharriri yuklanmadi. Sahifani yangilang.';
            status.dataset.state = 'error';
            return;
        }
        const draft = window.getAssignmentEditorParts();
        const originalLabel = button.textContent;
        button.disabled = true;
        button.textContent = 'AI vazifa tuzmoqda...';
        status.textContent = '';
        status.dataset.state = '';

        try{
            const response = await fetch(panel.dataset.generateUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfInput.value,
                    'Accept': 'application/json'
                },
                body: JSON.stringify({
                    lesson_id: lessonId,
                    topic: topicText,
                    question_count: requestedQuestionCount,
                    level_preference: levelPreference.value,
                    score: score,
                    draft_title: draft.title,
                    draft_description: draft.description
                })
            });
            const result = await response.json();
            if(!response.ok || !result.success){
                throw new Error(result.error || 'AI vazifa yarata olmadi.');
            }

            window.setAssignmentEditorContent(
                result.assignment.title,
                result.assignment.description
            );
            setFormValue('assignment_type', result.assignment.assignment_type);
            setFormValue('level', result.assignment.level);

            const typeLabels = {
                text: 'matnli javob',
                code: 'kod yozish',
                file: 'fayl yuklash'
            };
            const levelLabels = {
                easy: 'oson',
                medium: 'o‘rta',
                hard: 'qiyin'
            };
            status.textContent =
                'Vazifa tayyor: ' +
                result.assignment.question_count +
                ' ta masala, ' +
                typeLabels[result.assignment.assignment_type] +
                ' turi, ' +
                levelLabels[result.assignment.level] +
                ' daraja. Saqlashdan oldin tekshirib oling.';
            status.dataset.state = 'success';
        }catch(error){
            status.textContent = error.message || 'AI vazifa yaratishda xatolik yuz berdi.';
            status.dataset.state = 'error';
        }finally{
            button.disabled = false;
            button.textContent = originalLabel;
        }
    });
})();
