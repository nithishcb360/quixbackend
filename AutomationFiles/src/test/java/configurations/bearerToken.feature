Feature: Generate bearer token for API scenarios

  Background:
    * url baseUrl  
    * def Authenticator = Java.type('utils.OTP')
    * def MFA = new Authenticator()
@configure
  Scenario: Generate bearer token
  	Given url auth.path     
    And request auth.payload
    When method post
    And print responseStatus
    Then status 200
    * def access_token1 = response.data.accessToken
    Then print access_token1
    Then def TwoFactor = MFA.genOTP("JBUU4PIBIVOVSJR7")
    And print TwoFactor
    * header Authorization = 'Bearer ' + access_token1
    And request {"otp": "#(TwoFactor)"}
    Given path ''
    When method post
    And print responseStatus
    Then status 200
    * def access_token2 = response.data.accessToken
    Then print access_token2
    
 @configurewomfa
  Scenario: Generate bearer token
  	Given url auth.path      
    And request auth.payload
    When method post
    And print responseStatus
    Then status 200
    * def access_token1 = response.data.accessToken
    Then print access_token1
    