'use strict';
document.querySelectorAll('[data-goal]').forEach(button => {
  button.addEventListener('click', () => {
    const form = document.querySelector('.ai-form');
    form.elements.goal.value = button.dataset.goal;
    form.elements.budget.focus();
  });
});
