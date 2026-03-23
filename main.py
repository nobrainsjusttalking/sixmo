from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth
from langchain.chat_models import init_chat_model
import yaml
from bs4 import BeautifulSoup
import json
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage
import logging
import time

PAGE_URL = "https://sixmo.ru/"

def wait_for_selectors_to_load(page, selectors: list):
    for selector in selectors:
        try:
            page.wait_for_selector(selector, timeout=100000)
        except Exception as e:
            raise Exception(f"Selector '{selector}' failed to load: {str(e)}")

    return page

def parse_page_for_ai_model(htmldom: str):
    # use the dom format in AGENT.md
    # Parse HTML DOM to extract form fields for AI model
    # Returns a structured representation of the form
    
    soup = BeautifulSoup(htmldom, 'html.parser')
    
    form_data = {
        "stage": "",
        "title": "",
        "description": "",
        "fields": []
    }
    
    # Extract stage information
    step_header = soup.find('div', class_='step-header')
    if step_header:
        eyebrow = step_header.find('p', class_='eyebrow')
        if eyebrow:
            form_data["stage"] = eyebrow.get_text(strip=True)
        
        h2 = step_header.find('h2')
        if h2:
            form_data["title"] = h2.get_text(strip=True)
        
        p = step_header.find('p')
        if p and not p.get('class'):
            form_data["description"] = p.get_text(strip=True)
    
    # Extract form fields
    field_grid = soup.find('div', class_='field-grid')
    if field_grid:
        field_shells = field_grid.find_all('div', class_='field-shell')
        
        for field_shell in field_shells:
            field_info = {
                "field_key": field_shell.get('data-field-key', ''),
                "block_number": "",
                "label": "",
                "helper_text": "",
                "input_type": "",
                "input_id": "",
                "placeholder": "",
                "options": [],
                "required": True  # Assume all fields are required
            }
            
            # Extract block number
            field_index = field_shell.find('span', class_='field-index')
            if field_index:
                field_info["block_number"] = field_index.get_text(strip=True)
            
            # Extract label and helper text
            label_pocket = field_shell.find('div', class_='label-pocket')
            if label_pocket:
                label = label_pocket.find('label', class_='field-label')
                if label:
                    field_info["label"] = label.get_text(strip=True)
                    field_info["input_id"] = label.get('for', '')
                
                helper = label_pocket.find('p', class_='field-helper')
                if helper:
                    field_info["helper_text"] = helper.get_text(strip=True)
            
            # Extract input details
            input_rail = field_shell.find('div', class_='input-rail')
            if input_rail:
                # Check for input field
                input_field = input_rail.find('input')
                if input_field:
                    field_info["input_type"] = input_field.get('type', 'text')
                    field_info["placeholder"] = input_field.get('placeholder', '')
                
                # Check for select field
                select_field = input_rail.find('select')
                if select_field:
                    field_info["input_type"] = "select"
                    field_info["input_id"] = select_field.get('id', '')
                    
                    # Extract options
                    options = select_field.find_all('option')
                    for option in options:
                        if option.get('value'):  # Skip empty option
                            field_info["options"].append({
                                "value": option.get('value', ''),
                                "text": option.get_text(strip=True)
                            })
            
            form_data["fields"].append(field_info)
    
    # Return as JSON string for AI model consumption
    return json.dumps(form_data, indent=2, ensure_ascii=False)

# Response format schema for AI-generated form responses
class FormFieldResponse(BaseModel):
    """Schema for individual form field response"""
    field_key: str = Field(..., description="Unique identifier of the form field")
    value: str = Field(..., description="Value to fill in the form field")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score for the response")
    reasoning: Optional[str] = Field(default=None, description="Optional reasoning for the response")

class FormStepResponse(BaseModel):
    """Schema for complete form step response"""
    step_number: int = Field(..., description="Step number (1-indexed)")
    stage_title: str = Field(..., description="Title of the current stage")
    responses: List[FormFieldResponse] = Field(..., description="Responses for each field in this step")
    next_action: str = Field(default="continue", description="Next action: 'continue', 'upload_file', or 'submit'")

class FileUploadResponse(BaseModel):
    """Schema for file upload step response"""
    step_number: int = Field(..., description="Step number where file upload occurs")
    file_path: str = Field(..., description="Path to the file to upload")
    file_description: Optional[str] = Field(default=None, description="Optional description of the file")
    file_type: str = Field(default="image", description="Type of file: 'image', 'document', 'other'")

class CompleteFormResponse(BaseModel):
    """Schema for complete form automation response"""
    steps: List[FormStepResponse] = Field(..., description="Responses for all form steps")
    file_upload: Optional[FileUploadResponse] = Field(default=None, description="File upload details if required")
    final_message: Optional[str] = Field(default=None, description="Final message or result from form submission")

def determine_response_format(page_html_content):
    """
    Analyze the page HTML content to determine the appropriate response format
    for AI-generated form responses.
    
    Args:
        page_html_content: HTML content of the page
        
    Returns:
        Dict[str, Any]: Configuration for response generation including:
            - has_file_upload: bool indicating if this step requires file upload
            - step_number: int current step number
            - stage_type: str type of stage (text_input, file_upload, etc.)
            - response_requirements: dict with specific requirements
    """
    soup = BeautifulSoup(page_html_content, 'html.parser')
    
    # Default response format
    response_format = {
        "has_file_upload": False,
        "step_number": 1,
        "stage_type": "text_input",
        "response_requirements": {
            "field_types": [],
            "required_fields": [],
            "max_lengths": {},
            "options": {}
        }
    }
    
    # Extract stage information
    step_header = soup.find('div', class_='step-header')
    if step_header:
        eyebrow = step_header.find('p', class_='eyebrow')
        if eyebrow:
            stage_text = eyebrow.get_text(strip=True)
            # Check if this is a file upload stage
            if "upload" in stage_text.lower() or "file" in stage_text.lower():
                response_format["has_file_upload"] = True
                response_format["stage_type"] = "file_upload"
            
            # Extract step number from stage text
            import re
            step_match = re.search(r'Stage\s+(\d+)', stage_text)
            if step_match:
                response_format["step_number"] = int(step_match.group(1))
    
    # Analyze form fields
    field_grid = soup.find('div', class_='field-grid')
    if field_grid:
        field_shells = field_grid.find_all('div', class_='field-shell')
        
        for field_shell in field_shells:
            field_key = field_shell.get('data-field-key', '')
            
            # Check input type
            input_rail = field_shell.find('div', class_='input-rail')
            if input_rail:
                # Check for input field
                input_field = input_rail.find('input')
                if input_field:
                    input_type = input_field.get('type', 'text')
                    response_format["response_requirements"]["field_types"].append({
                        "field_key": field_key,
                        "type": input_type
                    })
                    
                    # Check for maxlength attribute
                    maxlength = input_field.get('maxlength')
                    if maxlength:
                        response_format["response_requirements"]["max_lengths"][field_key] = int(maxlength)
                
                # Check for select field
                select_field = input_rail.find('select')
                if select_field:
                    response_format["response_requirements"]["field_types"].append({
                        "field_key": field_key,
                        "type": "select"
                    })
                    
                    # Extract options
                    options = select_field.find_all('option')
                    option_list = []
                    for option in options:
                        if option.get('value'):
                            option_list.append({
                                "value": option.get('value', ''),
                                "text": option.get_text(strip=True)
                            })
                    
                    if option_list:
                        response_format["response_requirements"]["options"][field_key] = option_list
            
            # All fields appear to be required based on the form structure
            response_format["response_requirements"]["required_fields"].append(field_key)
    
    # Check for file upload elements
    file_input = soup.find('input', {'type': 'file'})
    if file_input:
        response_format["has_file_upload"] = True
        response_format["stage_type"] = "file_upload"
        
        # Extract file type restrictions
        accept = file_input.get('accept', '')
        if accept:
            response_format["response_requirements"]["file_types"] = accept.split(',')
    
    # Check button text to determine next action
    submit_button = soup.find('button', class_='primary-button')
    if submit_button:
        button_text = submit_button.get_text(strip=True)
        if "upload" in button_text.lower() or "choose" in button_text.lower():
            response_format["has_file_upload"] = True
            response_format["stage_type"] = "file_upload"
    
    return response_format

def prompt_ai_to_respond_in_formatted_way(model, page_message: str, response_format: Dict[str, Any]) -> CompleteFormResponse:
    """
    Generate AI responses for form fields based on parsed page structure.
    
    Args:
        model: The AI model instance (e.g., LangChain chat model)
        page_message: JSON string from parse_page_for_ai_model containing form structure
        response_format: Configuration dict with response generation parameters
    
    Returns:
        CompleteFormResponse: Structured responses for all form fields
    """
    try:
        # Parse the page message (JSON from parse_page_for_ai_model)
        form_data = json.loads(page_message)
        
        # Extract form context
        stage = form_data.get("stage", "")
        title = form_data.get("title", "")
        description = form_data.get("description", "")
        fields = form_data.get("fields", [])
        
        # Prepare context for AI
        context = f"""
        You are filling out a multi-step form for testing purposes.
        
        Current Stage: {stage}
        Title: {title}
        Description: {description}
        
        Form Fields:
        {json.dumps(fields, indent=2)}
        
        Instructions:
        1. Generate appropriate test values for each field
        2. For text fields: Use realistic but clearly test values
        3. For select fields: Choose any valid option
        4. All fields are required unless specified otherwise
        5. The content doesn't need to be semantically correct - this is just a test
        
        Response Format: Provide responses in the structured format specified.
        """
        
        # Create system prompt with response format schema
        system_prompt = f"""
        You are an AI assistant that fills out web forms for testing purposes.
        Generate appropriate test values for the form fields below.
        
        IMPORTANT: You MUST respond with a valid JSON object matching this schema:
        {CompleteFormResponse.schema_json(indent=2)}
        
        For the current step, create a FormStepResponse with:
        - step_number: 1 (for first stage, increment for subsequent stages)
        - stage_title: "{title}"
        - responses: One FormFieldResponse for each field in the form
        - next_action: "continue" (or "upload_file" if stage indicates file upload)
        
        Example field response:
        {{
            "field_key": "favorite_color",
            "value": "Blue",
            "confidence": 0.9,
            "reasoning": "Test value for color field"
        }}
        
        If this is a file upload stage, include a FileUploadResponse with:
        - file_path: "./test_files/sample.jpg"
        - file_description: "Test image for upload"
        - file_type: "image"
        """
        
        # Prepare messages for the AI model
        messages = [
            HumanMessage(content=system_prompt),
            HumanMessage(content=context)
        ]
        
        # Get response from AI model
        ai_response = model.invoke(messages)
        
        # Parse the response (assuming JSON output)
        response_content = ai_response.content
        print("=== RESPONSE ===")

        # Try to extract JSON from response (handles cases where response includes markdown)
        if "```json" in response_content:
            # Extract JSON from code block
            json_start = response_content.find("```json") + 7
            json_end = response_content.find("```", json_start)
            json_str = response_content[json_start:json_end].strip()
        elif "```" in response_content:
            # Extract from generic code block
            json_start = response_content.find("```") + 3
            json_end = response_content.find("```", json_start)
            json_str = response_content[json_start:json_end].strip()
        else:
            # Assume the whole response is JSON
            json_str = response_content.strip()
        
        # Parse and validate the response
        print(json_str)
        response_data = json.loads(json_str)
        return CompleteFormResponse(**response_data)
        
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse AI response as JSON: {str(e)}")
    except Exception as e:
        raise RuntimeError(f"Error generating AI responses: {str(e)}")

def _setup_logger():
    """Set up and return logger for form interaction."""
    logging.basicConfig(level=logging.INFO)
    return logging.getLogger(__name__)

def _verify_current_step(page, logger, expected_stage_title: str) -> str:
    """Verify we're on the correct step by checking stage title."""
    html_content = page.content()
    soup = BeautifulSoup(html_content, 'html.parser')
    
    step_header = soup.find('div', class_='step-header')
    current_stage = ""
    if step_header:
        eyebrow = step_header.find('p', class_='eyebrow')
        if eyebrow:
            current_stage = eyebrow.get_text(strip=True)
    
    logger.info(f"Current stage detected: {current_stage}")
    return current_stage

def _fill_field_by_label_association(page, logger, field_key: str, value: str) -> bool:
    """Try to fill field by finding associated label."""
    try:
        label_selector = f'label:has-text("{field_key}"), [for*="{field_key}"]'
        page.wait_for_selector(label_selector, timeout=5000)
        label = page.locator(label_selector)
        
        input_id = label.get_attribute('for')
        if input_id:
            input_element = page.locator(f'#{input_id}')
            input_element.fill(value)
            logger.info(f"Filled field '{field_key}' using label association")
            return True
    except:
        logger.error(f"Could not fill field '{field_key}' using label association")
    return False

def _fill_field_by_data_field_key(page, logger, field_key: str, value: str) -> bool:
    """Fill a field using data-field-key attribute."""
    field_selector = f'[data-field-key="{field_key}"]'
    
    try:
        page.wait_for_selector(field_selector, timeout=10000)
        field_element = page.locator(field_selector)
        
        # Try to find input or select within the field
        input_element = field_element.locator('input, select')
        
        if input_element.count() > 0:
            # First try select_option (works for both select and input with options)
            try:
                input_element.select_option(value)
                logger.info(f"Selected option '{value}' for field '{field_key}'")
                time.sleep(0.5)
                return True
            except:
                # If select_option fails, try fill for text inputs
                try:
                    input_element.fill(value)
                    logger.info(f"Filled text field '{field_key}' with '{value}'")
                    time.sleep(0.5)
                    return True
                except Exception as e2:
                    logger.error(f"Both select_option and fill failed for field '{field_key}': {str(e2)}")
                    return False
        else:
            logger.warning(f"No input element found for field '{field_key}'")
            return False
            
    except Exception as e:
        logger.error(f"Error filling field '{field_key}' by data-field-key: {str(e)}")
        return False

# 6. Also need to improve _fill_field_by_label_association:
#    - Should look for label within the same field-shell using the data-field-key
#    - Or find label by for attribute matching input id within the field-shell

def _fill_field_by_label_association(page, logger, field_key: str, value: str) -> bool:
    """Try to fill field by finding associated label."""
    try:
        # First try to find the field-shell by data-field-key
        field_selector = f'[data-field-key="{field_key}"]'
        field_element = page.locator(field_selector)
        
        # Find label within this field-shell
        label = field_element.locator('label.field-label')
        if label.count() > 0:
            input_id = label.get_attribute('for')
            if input_id:
                input_element = page.locator(f'#{input_id}')
                if input_element.count() > 0:
                    # Try both methods for the input element
                    try:
                        input_element.select_option(value)
                        logger.info(f"Filled field '{field_key}' using label association (select)")
                        return True
                    except:
                        try:
                            input_element.fill(value)
                            logger.info(f"Filled field '{field_key}' using label association (fill)")
                            return True
                        except:
                            pass
    except:
        pass
    
    logger.error(f"Could not fill field '{field_key}' using label association")
    return False


def _fill_form_field(page, logger, field_response: FormFieldResponse) -> bool:
    """Fill a single form field using multiple strategies."""
    field_key = field_response.field_key
    value = field_response.value
    confidence = field_response.confidence
    
    logger.info(f"Filling field '{field_key}' with value '{value}' (confidence: {confidence})")
    
    # Try primary method first
    if _fill_field_by_data_field_key(page, logger, field_key, value):
        return True
    
    # Fallback to label association
    if _fill_field_by_label_association(page, logger, field_key, value):
        return True
    
    logger.error(f"Failed to fill field '{field_key}' using any method")
    return False
# 7. The _fill_form_field function itself is fine, but the helper functions need these fixes.
#    The main issue is in _fill_field_by_data_field_key not properly handling select elements.
def _handle_file_upload_step(page, logger, file_upload: Optional[FileUploadResponse]) -> bool:
    """Handle file upload step if present."""
    if not file_upload:
        logger.info("No file upload details provided")
        return True
    
    file_response = file_upload
    logger.info(f"Uploading file: {file_response.file_path}")
    
    try:
        page.wait_for_selector('input[type="file"]', timeout=10000)
        file_input = page.locator('input[type="file"]')
        # currently just going to hardcode the filepath to sample...
        file_input.set_input_files("./test_files/sample.txt")# file_response.file_path)
        logger.info(f"File '{file_response.file_path}' uploaded successfully")
        
        page.wait_for_selector('button.primary-button', timeout=5000)
        page.click('button.primary-button')
        time.sleep(2)
        return True
        
    except Exception as e:
        logger.error(f"Error during file upload: {str(e)}")
        return False

def _click_continue_button(page, logger, next_action: str) -> bool:
    """Click the continue/submit button based on next action."""
    button_text = "Continuing" if next_action == 'continue' else "Submit"
    button_selector = f'button:has-text("{button_text}"), button.primary-button'
    
    logger.info(f"Clicking '{button_text}' button")
    
    try:
        page.wait_for_selector(button_selector, timeout=10000)
        page.click(button_selector)
        
        time.sleep(2)
        
        # Check if we're on a new step
        try:
            page.wait_for_selector('.step-card', timeout=5000)
            logger.info("Next step loaded successfully")
        except:
            logger.info("Form step transition detected")
        
        return True
        
    except Exception as e:
        logger.error(f"Error clicking '{button_text}' button: {str(e)}")
        
        # Try alternative button selector
        try:
            page.click('button[type="submit"]')
            logger.info("Clicked submit button using alternative selector")
            return True
        except Exception as e2:
            logger.error(f"Failed to click any button: {str(e2)}")
            return False

def _process_form_step(page, logger, step_response: FormStepResponse, 
                      file_upload: Optional[FileUploadResponse]) -> bool:
    """Process a single form step."""
    logger.info(f"Processing step {step_response.step_number}: {step_response.stage_title}")
    
    # Wait for form to load
    logger.info("Waiting for form to load...")
    page.wait_for_selector('.step-card', timeout=15000)
    
    # Verify current step
    current_stage = _verify_current_step(page, logger, step_response.stage_title)
    
    # Fill all fields in this step
    for field_response in step_response.responses:
        if not _fill_form_field(page, logger, field_response):
            logger.warning(f"Failed to fill field {field_response.field_key}")
    
    # Handle next action
    next_action = step_response.next_action.lower()
    logger.info(f"Step {step_response.step_number} completed. Next action: {next_action}")
    
    if next_action == 'upload_file':
        logger.info("Preparing for file upload step")
        # File upload will be handled after clicking continue
    
    # Click continue button
    return _click_continue_button(page, logger, next_action)

def _extract_final_result(page, logger, ai_response: CompleteFormResponse) -> Dict[str, Any]:
    """Extract final result from page after form completion."""
    logger.info("Waiting for final result...")
    time.sleep(3)
    
    final_result = {
        "success": True,
        "message": ai_response.final_message or "Form completed successfully",
        "steps_completed": len(ai_response.steps),
        "timestamp": time.time()
    }
    
    # Try to extract any final message from the page
    try:
        final_element = page.locator('.success-message, .result-message, .final-message, h1, h2')
        if final_element.count() > 0:
            final_text = final_element.first.text_content()
            final_result["page_message"] = final_text.strip()
            logger.info(f"Final page message: {final_text.strip()}")
    except:
        pass
    
    return final_result

def _handle_error(page, logger, error: Exception) -> Dict[str, Any]:
    """Handle errors during form interaction."""
    logger.error(f"Error during form interaction: {str(error)}")
    
    # Capture screenshot for debugging
    try:
        screenshot_path = f"error_screenshot_{int(time.time())}.png"
        page.screenshot(path=screenshot_path)
        logger.info(f"Screenshot saved to {screenshot_path}")
    except:
        pass
    
    return {
        "success": False,
        "error": str(error),
        "timestamp": time.time()
    }

def interact_with_page_with_ai_generated_answers(page, ai_response: CompleteFormResponse) -> Dict[str, Any]:
    """
    Interact with the web page using AI-generated answers to fill out the form.
    
    Args:
        page: Playwright page object
        ai_response: CompleteFormResponse containing AI-generated answers for all steps
        
    Returns:
        Dict[str, Any]: Result of form submission including final message
    """
    
    logger = _setup_logger()
    logger.info("Starting form interaction with AI-generated answers")
    
    try:
        # Process each step in the AI response
        for step_response in ai_response.steps:
            if not _process_form_step(page, logger, step_response, ai_response.file_upload):
                raise Exception(f"Failed to process step {step_response.step_number}")
        
        # Handle file upload if specified (after all steps)
        if ai_response.file_upload:
            if not _handle_file_upload_step(page, logger, ai_response.file_upload):
                logger.warning("File upload may have failed")
        
        # Extract final result
        final_result = _extract_final_result(page, logger, ai_response)
        
        logger.info("Form interaction completed successfully")
        #page.close()
        return final_result
        
    except Exception as e:
        error_result = _handle_error(page, logger, e)
        #page.close()
        return error_result

def go_to_page(browser, url: str):
    page = browser.new_page()
    page.goto(url)
    return page

def start_engine():
    return sync_playwright().start()

def click_selector(page, selector: str):
    try:
        page.wait_for_selector(selector, timeout=10000)
        page.locator(selector).dispatch_event("click") # .click(force=True)
        return True
    except Exception as e:
        raise Exception(f"Failed to click selector '{selector}': {str(e)}")

def main():
    # load config.yaml
    with open("config.yml", "r") as f:
        config = yaml.safe_load(f)

    model = init_chat_model(
        **config.get("model")
    )

    with Stealth().use_sync(sync_playwright()) as engine:
        browser = engine.chromium.launch(headless=False)
        page = browser.new_page()

        # go to sixmo.ru
        page.goto(PAGE_URL) # = go_to_page(engine, PAGE_URL)
        
        # we'll be given a briefing page
        wait_for_selectors_to_load(page, ["button.primary-button"])
        print("waited for first page to load")

        # needs to click page selector button.primary-button[type=button]
        time.sleep(5)
        click_selector(page, "button.primary-button")
        print("clicked")
        # we should wait for the page to load

        # now ai should generate answer
        for i in range(2): # temporary for now, should look for selectors incase the quiz is of variable length...
            print(f"=== FORM {i} ===")
            wait_for_selectors_to_load(page, ["p.eyebrow", "div.field-grid"])
            print("waited for form")
            page_parsed = parse_page_for_ai_model(page.content())
            response_format = determine_response_format(page.content())
            ai_response = prompt_ai_to_respond_in_formatted_way(model, page_parsed, response_format)
            interact_with_page_with_ai_generated_answers(page, ai_response)
            click_selector(page, "button.primary-button")
            print(f"clicked end of form {i}")
            time.sleep(5)

if __name__ == "__main__":
    print("starting")
    main()
