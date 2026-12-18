document.addEventListener('DOMContentLoaded', function(){
    const starterCode = {
        cpp: '#include <iostream>\n\n'
            + 'using namespace std;\n\n'
            + 'int main() {\n'
            + '    cout << "Salom, dunyo!";\n'
            + '    return 0;\n'
            + '}',
        python: 'print("Salom, dunyo!")',
        java: 'public class Main {\n'
            + '    public static void main(String[] args) {\n'
            + '        System.out.println("Salom, dunyo!");\n'
            + '    }\n'
            + '}'
    };
    const editors = [];

    document.querySelectorAll('.inline-code-compiler').forEach(function(compiler){
        const language = compiler.dataset.language;
        const editorElement = compiler.querySelector('.inline-code-editor');
        const source = compiler.querySelector('.inline-code-source');
        const initialSource = compiler.querySelector(
            '.inline-code-initial-source'
        );
        const stdin = compiler.querySelector('.inline-code-stdin');
        const output = compiler.querySelector('.inline-code-output');
        const runButton = compiler.querySelector('.inline-code-run');
        const assignment = compiler.closest('.assignment-content');
        const form = compiler.closest('form')
            || (
                assignment
                && assignment.querySelector('[data-assignment-submission]')
            );
        const submissionSource = form
            && form.querySelector('.inline-code-submission-source');
        const csrfTokenInput = compiler.querySelector(
            '[name=csrfmiddlewaretoken]'
        ) || (form && form.querySelector('[name=csrfmiddlewaretoken]'));
        const csrfToken = csrfTokenInput ? csrfTokenInput.value : '';
        const editor = ace.edit(editorElement);

        editor.setTheme('ace/theme/monokai');
        editor.session.setMode(
            language === 'python'
                ? 'ace/mode/python'
                : language === 'java'
                    ? 'ace/mode/java'
                    : 'ace/mode/c_cpp'
        );
        editor.setOptions({
            fontSize: 15,
            showPrintMargin: false,
            useSoftTabs: true,
            tabSize: 4
        });
        editor.setValue(
            initialSource
                ? initialSource.value
                : (starterCode[language] || ''),
            -1
        );
        editor.setReadOnly(compiler.dataset.readonly === 'true');
        editors.push({
            editor: editor,
            assignment: assignment
        });

        function syncSource(){
            const code = editor.getValue();
            if(source){
                source.value = code;
            }
            if(submissionSource){
                submissionSource.value = code;
            }
        }

        editor.session.on('change', syncSource);
        syncSource();

        runButton.addEventListener('click', async function(){
            runButton.disabled = true;
            output.textContent = 'Compiler ishlayapti...';

            try{
                const response = await fetch(compiler.dataset.runUrl, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken,
                        'Accept': 'application/json'
                    },
                    body: JSON.stringify({
                        source_code: editor.getValue(),
                        stdin: stdin.value
                    })
                });
                const result = await response.json();

                if(!response.ok){
                    throw new Error(
                        result.error || 'Compiler so‘rovini bajarib bo‘lmadi.'
                    );
                }

                const sections = [];
                if(result.compile_output){
                    sections.push('Kompilyatsiya:\n' + result.compile_output);
                }
                if(result.stdout){
                    sections.push('Chiqish:\n' + result.stdout);
                }
                if(result.stderr){
                    sections.push('Xatolik:\n' + result.stderr);
                }
                if(result.status){
                    sections.push('Holat: ' + result.status);
                }

                output.textContent = sections.length
                    ? sections.join('\n\n')
                    : 'Dastur bajarildi, chiqish ma’lumoti yo‘q.';
            }catch(error){
                output.textContent = '❌ ' + error.message;
            }finally{
                runButton.disabled = false;
            }
        });

        const codeSubmissionSource = submissionSource || source;
        if(form && codeSubmissionSource){
            form.addEventListener('submit', function(event){
                syncSource();
                if(!codeSubmissionSource.value.trim()){
                    event.preventDefault();
                    output.textContent = 'Topshirishdan oldin kod yozing.';
                    editor.focus();
                }
            });
        }
    });

    function isInlineCompilerInput(target){
        return Boolean(
            target
            && target.classList
            && target.classList.contains('ace_text-input')
            && target.closest('.inline-code-compiler')
        );
    }

    function showPasteNotice(target){
        if(!isInlineCompilerInput(target)){
            return;
        }

        const assignment = target.closest('.assignment-content');
        const notice = assignment
            && assignment.querySelector('.code-paste-notice');
        if(notice){
            notice.hidden = false;
        }
    }

    document.addEventListener('paste', function(event){
        if(isInlineCompilerInput(event.target)){
            event.preventDefault();
            showPasteNotice(event.target);
        }
    }, true);

    document.addEventListener('drop', function(event){
        if(isInlineCompilerInput(event.target)){
            event.preventDefault();
            showPasteNotice(event.target);
        }
    }, true);

    document.addEventListener('beforeinput', function(event){
        if(
            (event.inputType === 'insertFromPaste'
                || event.inputType === 'insertFromDrop')
            && isInlineCompilerInput(event.target)
        ){
            event.preventDefault();
            showPasteNotice(event.target);
        }
    }, true);

    document.addEventListener('keydown', function(event){
        if(!isInlineCompilerInput(event.target)){
            return;
        }

        const isPasteShortcut =
            (event.ctrlKey || event.metaKey)
            && event.key.toLowerCase() === 'v';
        const isShiftInsert = event.shiftKey && event.key === 'Insert';

        if(isPasteShortcut || isShiftInsert){
            event.preventDefault();
            showPasteNotice(event.target);
        }
    }, true);

    window.addEventListener('assignment-shown', function(event){
        editors.forEach(function(item){
            if(
                item.assignment
                && item.assignment.id === 'assignment-' + event.detail.id
            ){
                item.editor.resize();
            }
        });
    });
});
