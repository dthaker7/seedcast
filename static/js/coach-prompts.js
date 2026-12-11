document.querySelectorAll('.coach-prompt[data-prompt]').forEach(button => {
  button.addEventListener('click', () => {
    const input = document.querySelector('textarea[name="question"]');
    if (input) {
      input.value = button.dataset.prompt;
      input.focus();
    }
  });
});
