import base64
from openai import OpenAI, APIError, APIConnectionError, RateLimitError
from typing import Optional
import logging

# Optional anthropic import
try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

logger = logging.getLogger(__name__)


class AIDescriberError(Exception):
    """Custom exception for AI describer errors"""
    pass


class AIDescriber:
    """Generates AI descriptions for uploaded files using OpenAI or Anthropic"""
    
    def __init__(self, api_key: str = None, anthropic_api_key: str = None):
        """
        Initialize AI client(s)
        
        Args:
            api_key: OpenAI API key (optional)
            anthropic_api_key: Anthropic API key (optional)
            
        Raises:
            AIDescriberError: If no API key is provided or Anthropic not installed
        """
        self.openai_client = None
        self.anthropic_client = None
        self.use_anthropic = False
        
        # Initialize OpenAI if provided
        if api_key:
            try:
                self.openai_client = OpenAI(api_key=api_key)
                logger.info("OpenAI client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {str(e)}")
        
        # Initialize Anthropic if provided
        if anthropic_api_key:
            if not ANTHROPIC_AVAILABLE:
                raise AIDescriberError("Anthropic library is not installed. Install it with: pip install anthropic")
            try:
                self.anthropic_client = Anthropic(api_key=anthropic_api_key)
                self.use_anthropic = True
                logger.info("Anthropic client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Anthropic client: {str(e)}")
        
        # Ensure at least one client is initialized
        if not self.openai_client and not self.anthropic_client:
            raise AIDescriberError("At least one API key (OpenAI or Anthropic) is required")
    
    def generate_description(self, file_content: bytes, file_name: str, file_type: str) -> str:
        """
        Generate AI description for a file
        
        Args:
            file_content: Raw file bytes
            file_name: Name of the file
            file_type: MIME type of the file
            
        Returns:
            AI-generated description string
            
        Raises:
            AIDescriberError: If description generation fails
        """
        if not file_content:
            raise AIDescriberError("File content is empty")
        
        if not file_name:
            raise AIDescriberError("File name is required")
        
        try:
            # Determine file category and generate appropriate prompt
            if file_type and file_type.startswith('image/'):
                if self.use_anthropic and self.anthropic_client:
                    return self._describe_image_anthropic(file_content)
                else:
                    return self._describe_image(file_content)
            else:
                if self.use_anthropic and self.anthropic_client:
                    return self._describe_text_anthropic(file_content, file_name)
                else:
                    return self._describe_text(file_content, file_name)
        except AIDescriberError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error generating description for {file_name}: {str(e)}")
            raise AIDescriberError(f"Failed to generate description: {str(e)}")
    
    def _describe_image(self, file_content: bytes) -> str:
        """
        Generate description for an image file
        
        Args:
            file_content: Raw image bytes
            
        Returns:
            Image caption
            
        Raises:
            AIDescriberError: If description generation fails
        """
        try:
            # Encode image to base64
            image_base64 = base64.standard_b64encode(file_content).decode('utf-8')
            
            logger.info("Sending image to OpenAI for description")
            response = self.client.chat.completions.create(
                model='gpt-4-vision',
                max_tokens=256,
                messages=[
                    {
                        'role': 'user',
                        'content': [
                            {
                                'type': 'image_url',
                                'image_url': {
                                    'url': f'data:image/jpeg;base64,{image_base64}'
                                }
                            },
                            {
                                'type': 'text',
                                'text': 'Provide a brief, descriptive caption for this image in one or two sentences.'
                            }
                        ]
                    }
                ]
            )
            
            logger.info("Successfully generated image description")
            return response.choices[0].message.content
        except RateLimitError as e:
            logger.error(f"Rate limit exceeded: {str(e)}")
            raise AIDescriberError("Service is temporarily unavailable due to rate limiting")
        except APIConnectionError as e:
            logger.error(f"API connection error: {str(e)}")
            raise AIDescriberError("Failed to connect to AI service")
        except APIError as e:
            logger.error(f"API error: {str(e)}")
            raise AIDescriberError(f"AI service error: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error describing image: {str(e)}")
            raise AIDescriberError(f"Failed to describe image: {str(e)}")
    
    def _describe_text(self, file_content: bytes, file_name: str) -> str:
        """
        Generate summary for a text file
        
        Args:
            file_content: Raw text file bytes
            file_name: Name of the file
            
        Returns:
            Text summary
            
        Raises:
            AIDescriberError: If description generation fails
        """
        try:
            # Decode file content with multiple encoding attempts
            text = None
            for encoding in ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    text = file_content.decode(encoding)
                    logger.info(f"Successfully decoded with {encoding}")
                    break
                except (UnicodeDecodeError, AttributeError):
                    continue
            
            # Fallback: decode with errors ignored
            if text is None:
                text = file_content.decode('utf-8', errors='replace')
                logger.warning(f"Decoded with UTF-8 and error replacement")
            
            # Limit text size for API
            text_preview = text[:3000]
            
            logger.info(f"Sending text file '{file_name}' to OpenAI for summary")
            response = self.client.chat.completions.create(
                model='gpt-4',
                max_tokens=256,
                messages=[
                    {
                        'role': 'user',
                        'content': f'Provide a brief one or two sentence summary of this text file named "{file_name}":\n\n{text_preview}'
                    }
                ]
            )
            
            logger.info(f"Successfully generated text summary for '{file_name}'")
            return response.choices[0].message.content
        except RateLimitError as e:
            logger.error(f"Rate limit exceeded: {str(e)}")
            raise AIDescriberError("Service is temporarily unavailable due to rate limiting")
        except APIConnectionError as e:
            logger.error(f"API connection error: {str(e)}")
            raise AIDescriberError("Failed to connect to AI service")
        except APIError as e:
            logger.error(f"API error: {str(e)}")
            raise AIDescriberError(f"AI service error: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error describing text: {str(e)}")
            raise AIDescriberError(f"Failed to describe text: {str(e)}")
    
    def _describe_image_anthropic(self, file_content: bytes) -> str:
        """
        Generate description for an image file using Anthropic
        
        Args:
            file_content: Raw image bytes
            
        Returns:
            Image caption
            
        Raises:
            AIDescriberError: If description generation fails
        """
        try:
            # Encode image to base64
            image_base64 = base64.standard_b64encode(file_content).decode('utf-8')
            
            logger.info("Sending image to Anthropic for description")
            response = self.anthropic_client.messages.create(
                model='claude-sonnet-5',
                max_tokens=256,
                messages=[
                    {
                        'role': 'user',
                        'content': [
                            {
                                'type': 'image',
                                'source': {
                                    'type': 'base64',
                                    'media_type': 'image/jpeg',
                                    'data': image_base64
                                }
                            },
                            {
                                'type': 'text',
                                'text': 'Provide a brief, descriptive caption for this image in one or two sentences.'
                            }
                        ]
                    }
                ]
            )
            
            logger.info("Successfully generated image description with Anthropic")
            return response.content[0].text
        except Exception as e:
            logger.error(f"Unexpected error describing image with Anthropic: {str(e)}")
            raise AIDescriberError(f"Failed to describe image: {str(e)}")
    
    def _describe_text_anthropic(self, file_content: bytes, file_name: str) -> str:
        """
        Generate summary for a text file using Anthropic
        
        Args:
            file_content: Raw text file bytes
            file_name: Name of the file
            
        Returns:
            Text summary
            
        Raises:
            AIDescriberError: If description generation fails
        """
        try:
            # Decode file content with multiple encoding attempts
            text = None
            for encoding in ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    text = file_content.decode(encoding)
                    logger.info(f"Successfully decoded with {encoding}")
                    break
                except (UnicodeDecodeError, AttributeError):
                    continue
            
            # Fallback: decode with errors ignored
            if text is None:
                text = file_content.decode('utf-8', errors='replace')
                logger.warning(f"Decoded with UTF-8 and error replacement")
            
            # Limit text size for API
            text_preview = text[:3000]
            
            logger.info(f"Sending text file '{file_name}' to Anthropic for summary")
            response = self.anthropic_client.messages.create(
                model='claude-sonnet-5',
                max_tokens=256,
                messages=[
                    {
                        'role': 'user',
                        'content': f'Provide a brief one or two sentence summary of this text file named "{file_name}":\n\n{text_preview}'
                    }
                ]
            )
            
            logger.info(f"Successfully generated text summary for '{file_name}' with Anthropic")
            return response.content[0].text
        except Exception as e:
            logger.error(f"Unexpected error describing text with Anthropic: {str(e)}")
            raise AIDescriberError(f"Failed to describe text: {str(e)}")
