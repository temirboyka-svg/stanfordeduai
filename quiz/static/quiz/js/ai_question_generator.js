(function(){
    const panel = document.querySelector('[data-ai-question-generator]');
    if(!panel){
        return;
    }

    const form = panel.closest('form');
    const button = panel.querySelector('[data-ai-generate]');
    const status = panel.querySelector('[data-ai-status]');
    const topicInput = panel.querySelector('#ai-question-topic');
    const questionType = document.getElementById('id_question_type');
    const difficulty = document.getElementById('id_difficulty');
    const csrfInput = form && form.querySelector('[name=csrfmiddlewaretoken]');

    if(!form || !button || !status || !questionType || !difficulty){
        return;
    }

    function setField(id, value){
        const field = document.getElementById(id);
        if(!field){
            return;
        }
        field.value = value || '';
        field.dispatchEvent(new Event('input', {bubbles: true}));
    }

    function loadOptions(options){
        const optionContainer = document.getElementById('option-container');
        if(optionContainer && window.QuestionBuilder){
            window.QuestionBuilder.loadOptions(options);
            return;
        }

        const optionList = document.getElementById('quiz-option-list');
        const optionTemplate = document.getElementById('quiz-option-template');
        if(!optionList || !optionTemplate){
            return;
        }

        optionList.innerHTML = '';
        options.forEach(function(option){
            const row = optionTemplate.content.firstElementChild.cloneNode(true);
            row.querySelector('.quiz-option-input').value = option.text;
            const correctInput = row.querySelector('.quiz-option-correct-input');
            correctInput.checked = option.is_correct;
            optionList.appendChild(row);
        });
        questionType.dispatchEvent(new Event('change', {bubbles: true}));
    }

    button.addEventListener('click', async function(){
        if(!csrfInput){
            status.textContent = 'Xavfsizlik tokeni topilmadi. Sahifani yangilang.';
            status.dataset.state = 'error';
            return;
        }

        const oldButtonText = button.textContent;
        button.disabled = true;
        button.textContent = 'Savol yaratilmoqda...';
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
                    question_type: questionType.value,
                    difficulty: difficulty.value,
                    topic: topicInput ? topicInput.value.trim() : ''
                })
            });
            const result = await response.json();
            if(!response.ok || !result.success){
                throw new Error(result.error || 'AI savol yaratolmadi.');
            }

            const generated = result.question;
            setField('id_title', generated.title);
            setField('id_explanation', generated.explanation);
            setField('id_expected_answer', generated.expected_answer);
            setField('id_code', generated.code);
            setField('id_expected_code', generated.expected_code);
            loadOptions(generated.options || []);

            status.textContent = 'Savol tayyor. Tekshirib, kerak bo‘lsa tahrirlab saqlang.';
            status.dataset.state = 'success';
        }catch(error){
            status.textContent = error.message || 'AI savol yaratishda xatolik yuz berdi.';
            status.dataset.state = 'error';
        }finally{
            button.disabled = false;
            button.textContent = oldButtonText;
        }
    });
})();
