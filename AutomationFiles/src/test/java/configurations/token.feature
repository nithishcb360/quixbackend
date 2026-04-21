Feature: Generate token for API scenarios

  Background:
    * url baseUrl
    * def Authenticator = Java.type('utils.OTP')
    * def MFA = new Authenticator()
    
@configure
  Scenario: Generate  token
  	Given url auth.path
    * def user_name = auth.username
    * def pass_word = auth.password
    * print user_name
    * print pass_word
    And request {"email":"#(user_name)","password":"#(pass_word)"}
    When method post
    And print responseStatus
    Then status 200
    * def token1 = response.data.auth_token
    Then print token1
    Then def TwoFactor = MFA.genOTP("XSSQODJGIH5IRRVVUOJVTC5EM3DDKMEG")
    And print TwoFactor
    #* header Authorization = 'Token ' + token1
    And request {"token": "#(TwoFactor)"}
    Given path '/api/v1/auth/mfa/verify/'
    When method post
    And print responseStatus
    Then status 200
   
@configurewomfa   
Scenario: Generate  token
    Given url auth.path
    * def user_name = auth.username
    * def pass_word = auth.password
    * print user_name
    * print pass_word
    And request {"email":"#(user_name)","password":"#(pass_word)"}
    When method post
    And print responseStatus
    Then status 200
    * def token1 = response.data.auth_token
    Then print token1
  Feature: Generate token for API scenarios

  Background:
    * url baseUrl
    * def Authenticator = Java.type('utils.OTP')
    * def MFA = new Authenticator()
    
@configure
  Scenario: Generate  token
  	Given url auth.path    
    And request auth.payload
    When method post
    And print responseStatus
    Then status 200
    * def token_name = auth.token_key_name
  	* def token = response.data[token_name]
    Then print token
    Then def TwoFactor = MFA.genOTP("XSSQODJGIH5IRRVVUOJVTC5EM3DDKMEG")
    And print TwoFactor
    #* header Authorization = 'Token ' + token1
    And request {"token": "#(TwoFactor)"}
    Given path '/api/v1/auth/mfa/verify/'
    When method post
    And print responseStatus
    Then status 200
   
@configurewomfa   
Scenario: Generate  token
    Given url auth.path       
    And request auth.payload
    When method post
    And print responseStatus
    Then status 200
    * def token_name = auth.token_key_name
  	* def token = response.data[token_name]
  	And print token
   
  