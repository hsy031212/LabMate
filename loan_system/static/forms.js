const itemRows = document.querySelector('#item-rows');
const addItemButton = document.querySelector('#add-item');
const itemTemplate = document.querySelector('#item-template');

function updateRemoveButtons() {
  const buttons = itemRows.querySelectorAll('.remove-item');
  buttons.forEach((button) => button.toggleAttribute('data-visible', buttons.length > 1));
}

if (itemRows && addItemButton && itemTemplate) {
  addItemButton.hidden = false;
  updateRemoveButtons();
  addItemButton.addEventListener('click', () => {
    itemRows.append(itemTemplate.content.cloneNode(true));
    updateRemoveButtons();
    itemRows.lastElementChild.querySelector('select').focus();
  });
  itemRows.addEventListener('click', (event) => {
    const button = event.target.closest('.remove-item');
    if (button && itemRows.children.length > 1) {
      button.closest('.item-row').remove();
      updateRemoveButtons();
      addItemButton.focus();
    }
  });
}

const borrowedOn = document.querySelector('input[name="borrowed_on"]');
const dueOn = document.querySelector('input[name="due_on"]');
if (borrowedOn && dueOn) {
  const updateDueDateMinimum = () => { dueOn.min = borrowedOn.value; };
  borrowedOn.addEventListener('change', updateDueDateMinimum);
  updateDueDateMinimum();
}

const returnForm = document.querySelector('#return-form');
if (returnForm) {
  returnForm.addEventListener('submit', (event) => {
    const inputs = [...returnForm.querySelectorAll('.return-quantity')];
    const selected = inputs.filter((input) => input.value);
    if (!selected.length) {
      event.preventDefault();
      inputs[0].focus();
      window.alert('반납할 물품의 수량을 입력하세요.');
      return;
    }
    const summary = selected.map((input) => {
      const remaining = Number(input.max) - Number(input.value);
      return `${input.dataset.label} ${input.value}개${remaining ? ` (미반납 ${remaining}개)` : ''}`;
    });
    if (!window.confirm(`아래 수량을 반납할까요?\n\n${summary.join('\n')}`)) {
      event.preventDefault();
    }
  });
}
