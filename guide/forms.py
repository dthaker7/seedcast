from django import forms


class GuideQuestionForm(forms.Form):
    question = forms.CharField(
        max_length=500,
        label="What would you like explained?",
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "For example: How was my Seed Split calculated?",
            }
        ),
    )

    def clean_question(self):
        question = self.cleaned_data["question"].strip()
        if len(question) < 4:
            raise forms.ValidationError("Enter a complete question.")
        return question
